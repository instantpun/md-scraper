#!/usr/bin/env python3
"""
Web scraper for downloading documentation and converting to markdown.
Takes a YAML config file with URLs (supports glob patterns) and downloads/converts content.
"""

import argparse
import os
import re
import sys
from pathlib import Path
from typing import List, Set
from urllib.parse import urljoin, urlparse, urlunparse

import requests
import yaml
from bs4 import BeautifulSoup
from markdownify import markdownify as md


class DocumentationScraper:
    """Scraper for downloading and converting documentation to markdown."""
    
    def __init__(self, output_dir: str = "output"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self.visited_urls: Set[str] = set()
        
    def expand_glob_pattern(self, url_pattern: str) -> List[str]:
        """
        Expand URL glob patterns to actual URLs.
        Supports * and ** wildcards in the path portion of URLs.
        """
        parsed = urlparse(url_pattern)
        path = parsed.path
        
        # If no glob pattern, return as-is
        if '*' not in path and '**' not in path:
            return [url_pattern]
        
        # Try to find the base directory to start crawling from
        # For patterns like /docs/*.html, try fetching /docs/
        path_parts = [p for p in path.split('/') if p]
        if path_parts:
            # Remove the last part (which likely contains the glob pattern)
            path_dir = '/' + '/'.join(path_parts[:-1]) + '/'
        else:
            path_dir = '/'
        
        base_url = urlunparse((parsed.scheme, parsed.netloc, path_dir, '', '', ''))
        
        try:
            # Fetch the directory page to discover links
            response = self.session.get(base_url, timeout=10)
            response.raise_for_status()
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Find all links recursively
            links = set()
            self._collect_links(soup, base_url, links, parsed.netloc, max_depth=3)
            
            # Convert glob pattern to regex
            # Escape special regex chars except * and **
            pattern = path.replace('**', '__DOUBLE_STAR__')
            pattern = re.escape(pattern)
            pattern = pattern.replace('__DOUBLE_STAR__', '.*')
            pattern = pattern.replace(r'\*', '[^/]*')
            pattern = pattern.replace(r'\.\*', '.*')
            # Anchor to start of path
            pattern = '^' + pattern
            
            # Match URLs against pattern
            matching_urls = []
            for link in links:
                link_parsed = urlparse(link)
                if link_parsed.netloc == parsed.netloc:
                    if re.match(pattern, link_parsed.path):
                        matching_urls.append(link)
            
            return matching_urls if matching_urls else [url_pattern]
            
        except Exception as e:
            print(f"Warning: Could not expand glob pattern {url_pattern}: {e}")
            return [url_pattern]
    
    def _collect_links(self, soup: BeautifulSoup, base_url: str, links: set, 
                      netloc: str, max_depth: int = 3, current_depth: int = 0):
        """Recursively collect links from a page."""
        if current_depth >= max_depth:
            return
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            absolute_url = urljoin(base_url, href)
            link_parsed = urlparse(absolute_url)
            
            # Only follow links from the same domain
            if link_parsed.netloc == netloc and absolute_url not in links:
                links.add(absolute_url)
                
                # If it's a directory-like URL, try to fetch and crawl it
                path_basename = link_parsed.path.split('/')[-1] if link_parsed.path else ''
                if (link_parsed.path.endswith('/') or 
                    (not link_parsed.path.endswith(('.html', '.htm', '.md', '.pdf', '.txt')) and
                     '.' not in path_basename)):
                    try:
                        response = self.session.get(absolute_url, timeout=5)
                        if response.status_code == 200:
                            sub_soup = BeautifulSoup(response.content, 'html.parser')
                            self._collect_links(sub_soup, absolute_url, links, netloc, 
                                              max_depth, current_depth + 1)
                    except:
                        pass  # Skip if we can't fetch the page
    
    def download_and_convert(self, url: str) -> bool:
        """Download a URL and convert its content to markdown."""
        if url in self.visited_urls:
            return False
        
        self.visited_urls.add(url)
        
        try:
            print(f"Downloading: {url}")
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            # Parse HTML
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Convert to markdown
            html_content = str(soup)
            markdown_content = md(
                html_content,
                heading_style="ATX",
                bullets="-",
                strip=['a']  # Strip anchor tags but keep text
            )
            
            # Create filename from URL
            parsed = urlparse(url)
            path_parts = [p for p in parsed.path.split('/') if p]
            filename = path_parts[-1] if path_parts else 'index'
            
            # Clean filename
            filename = re.sub(r'[^\w\-_\.]', '_', filename)
            if not filename.endswith('.md'):
                filename += '.md'
            
            # Create subdirectory structure if needed
            if len(path_parts) > 1:
                subdir = self.output_dir / parsed.netloc / '/'.join(path_parts[:-1])
                subdir.mkdir(parents=True, exist_ok=True)
                output_path = subdir / filename
            else:
                subdir = self.output_dir / parsed.netloc
                subdir.mkdir(parents=True, exist_ok=True)
                output_path = subdir / filename
            
            # Save markdown
            output_path.write_text(markdown_content, encoding='utf-8')
            print(f"Saved: {output_path}")
            return True
            
        except requests.exceptions.RequestException as e:
            print(f"Error downloading {url}: {e}")
            return False
        except Exception as e:
            print(f"Error processing {url}: {e}")
            return False
    
    def scrape_from_config(self, config_path: str):
        """Scrape URLs from a YAML config file."""
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        if not config or 'urls' not in config:
            raise ValueError("Config file must contain a 'urls' key with a list of URLs")
        
        urls = config['urls']
        if not isinstance(urls, list):
            raise ValueError("'urls' must be a list")
        
        all_urls = []
        for url_pattern in urls:
            expanded = self.expand_glob_pattern(url_pattern)
            all_urls.extend(expanded)
        
        print(f"Found {len(all_urls)} URL(s) to process")
        
        success_count = 0
        for url in all_urls:
            if self.download_and_convert(url):
                success_count += 1
        
        print(f"\nCompleted: {success_count}/{len(all_urls)} URLs processed successfully")


def main():
    parser = argparse.ArgumentParser(
        description='Scrape documentation from websites and convert to markdown'
    )
    parser.add_argument(
        'config',
        type=str,
        help='Path to YAML configuration file'
    )
    parser.add_argument(
        '-o', '--output',
        type=str,
        default='output',
        help='Output directory for markdown files (default: output)'
    )
    
    args = parser.parse_args()
    
    if not os.path.exists(args.config):
        print(f"Error: Config file '{args.config}' not found", file=sys.stderr)
        sys.exit(1)
    
    scraper = DocumentationScraper(output_dir=args.output)
    try:
        scraper.scrape_from_config(args.config)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()

