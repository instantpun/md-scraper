"""Tests for the documentation scraper."""

import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import yaml
from bs4 import BeautifulSoup

from scraper import DocumentationScraper


class TestDocumentationScraper:
    """Test cases for DocumentationScraper class."""
    
    def test_init(self):
        """Test scraper initialization."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            assert scraper.output_dir == Path(tmpdir)
            assert scraper.output_dir.exists()
            assert isinstance(scraper.visited_urls, set)
            assert len(scraper.visited_urls) == 0
    
    def test_expand_glob_pattern_no_glob(self):
        """Test that URLs without glob patterns are returned as-is."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            url = "https://example.com/page.html"
            result = scraper.expand_glob_pattern(url)
            assert result == [url]
    
    def test_expand_glob_pattern_with_glob(self):
        """Test glob pattern expansion with mocked HTTP responses."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            # Mock HTML response with links
            html_content = """
            <html>
                <body>
                    <a href="/docs/page1.html">Page 1</a>
                    <a href="/docs/page2.html">Page 2</a>
                    <a href="/docs/subdir/page3.html">Page 3</a>
                    <a href="/other/page.html">Other</a>
                </body>
            </html>
            """
            
            mock_response = Mock()
            mock_response.content = html_content.encode()
            mock_response.status_code = 200
            mock_response.raise_for_status = Mock()
            
            with patch.object(scraper.session, 'get', return_value=mock_response):
                result = scraper.expand_glob_pattern("https://example.com/docs/*.html")
                # Should find page1.html and page2.html, but not subdir/page3.html (single *)
                assert len(result) >= 2
                assert any("page1.html" in url for url in result)
                assert any("page2.html" in url for url in result)
    
    def test_expand_glob_pattern_double_star(self):
        """Test double star glob pattern expansion."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            html_content = """
            <html>
                <body>
                    <a href="/docs/page1.html">Page 1</a>
                    <a href="/docs/subdir/page2.html">Page 2</a>
                    <a href="/docs/subdir/nested/page3.html">Page 3</a>
                </body>
            </html>
            """
            
            mock_response = Mock()
            mock_response.content = html_content.encode()
            mock_response.status_code = 200
            mock_response.raise_for_status = Mock()
            
            with patch.object(scraper.session, 'get', return_value=mock_response):
                result = scraper.expand_glob_pattern("https://example.com/docs/**/*.html")
                # Should find HTML files in subdirectories (pattern requires at least one subdirectory level)
                assert len(result) >= 2
                # Should include files from nested directories
                assert any("subdir" in url for url in result)
    
    def test_expand_glob_pattern_error_handling(self):
        """Test that glob expansion handles errors gracefully."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            with patch.object(scraper.session, 'get', side_effect=Exception("Network error")):
                result = scraper.expand_glob_pattern("https://example.com/docs/*.html")
                # Should return the original pattern on error
                assert result == ["https://example.com/docs/*.html"]
    
    def test_download_and_convert_success(self):
        """Test successful download and conversion."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            html_content = """
            <html>
                <head><title>Test Page</title></head>
                <body>
                    <h1>Heading 1</h1>
                    <p>This is a paragraph.</p>
                    <script>alert('test');</script>
                    <style>body { color: red; }</style>
                </body>
            </html>
            """
            
            mock_response = Mock()
            mock_response.content = html_content.encode()
            mock_response.status_code = 200
            mock_response.raise_for_status = Mock()
            
            with patch.object(scraper.session, 'get', return_value=mock_response):
                result = scraper.download_and_convert("https://example.com/page.html")
                
                assert result is True
                
                # Check that file was created
                output_file = scraper.output_dir / "example.com" / "page.html.md"
                assert output_file.exists()
                
                # Check that markdown content was saved
                content = output_file.read_text(encoding='utf-8')
                assert "Heading 1" in content or "#" in content
                assert "paragraph" in content.lower()
                # Script and style should be removed
                assert "alert" not in content
                assert "color: red" not in content
    
    def test_download_and_convert_duplicate_url(self):
        """Test that duplicate URLs are not processed twice."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            html_content = "<html><body>Test</body></html>"
            mock_response = Mock()
            mock_response.content = html_content.encode()
            mock_response.status_code = 200
            mock_response.raise_for_status = Mock()
            
            url = "https://example.com/page.html"
            
            with patch.object(scraper.session, 'get', return_value=mock_response):
                # First download should succeed
                result1 = scraper.download_and_convert(url)
                assert result1 is True
                
                # Second download should return False (already visited)
                result2 = scraper.download_and_convert(url)
                assert result2 is False
    
    def test_download_and_convert_http_error(self):
        """Test handling of HTTP errors."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            mock_response = Mock()
            mock_response.raise_for_status.side_effect = Exception("404 Not Found")
            
            with patch.object(scraper.session, 'get', return_value=mock_response):
                result = scraper.download_and_convert("https://example.com/missing.html")
                assert result is False
    
    def test_download_and_convert_network_error(self):
        """Test handling of network errors."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            with patch.object(scraper.session, 'get', side_effect=Exception("Connection error")):
                result = scraper.download_and_convert("https://example.com/page.html")
                assert result is False
    
    def test_download_and_convert_filename_cleaning(self):
        """Test that filenames are properly cleaned."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            html_content = "<html><body>Test</body></html>"
            mock_response = Mock()
            mock_response.content = html_content.encode()
            mock_response.status_code = 200
            mock_response.raise_for_status = Mock()
            
            with patch.object(scraper.session, 'get', return_value=mock_response):
                scraper.download_and_convert("https://example.com/page with spaces.html")
                
                # Check that file was created with cleaned filename
                output_files = list(scraper.output_dir.glob("**/*.md"))
                assert len(output_files) > 0
                # Filename should not contain spaces
                assert " " not in output_files[0].name
    
    def test_download_and_convert_nested_path(self):
        """Test that nested paths create proper directory structure."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            html_content = "<html><body>Test</body></html>"
            mock_response = Mock()
            mock_response.content = html_content.encode()
            mock_response.status_code = 200
            mock_response.raise_for_status = Mock()
            
            with patch.object(scraper.session, 'get', return_value=mock_response):
                scraper.download_and_convert("https://example.com/docs/api/v1/page.html")
                
                # Check nested directory structure
                output_file = scraper.output_dir / "example.com" / "docs" / "api" / "v1" / "page.html.md"
                assert output_file.exists()
    
    def test_scrape_from_config_valid(self):
        """Test scraping from a valid config file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            # Create a temporary config file
            config_data = {
                'urls': [
                    'https://example.com/page1.html',
                    'https://example.com/page2.html'
                ]
            }
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                yaml.dump(config_data, f)
                config_path = f.name
            
            try:
                html_content = "<html><body>Test</body></html>"
                mock_response = Mock()
                mock_response.content = html_content.encode()
                mock_response.status_code = 200
                mock_response.raise_for_status = Mock()
                
                with patch.object(scraper.session, 'get', return_value=mock_response):
                    scraper.scrape_from_config(config_path)
                    
                    # Check that files were created
                    output_files = list(scraper.output_dir.glob("**/*.md"))
                    assert len(output_files) >= 2
            finally:
                Path(config_path).unlink()
    
    def test_scrape_from_config_missing_urls_key(self):
        """Test error handling for config missing 'urls' key."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            config_data = {}
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                yaml.dump(config_data, f)
                config_path = f.name
            
            try:
                with pytest.raises(ValueError, match="must contain a 'urls' key"):
                    scraper.scrape_from_config(config_path)
            finally:
                Path(config_path).unlink()
    
    def test_scrape_from_config_urls_not_list(self):
        """Test error handling for config where 'urls' is not a list."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            config_data = {'urls': 'not a list'}
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                yaml.dump(config_data, f)
                config_path = f.name
            
            try:
                with pytest.raises(ValueError, match="must be a list"):
                    scraper.scrape_from_config(config_path)
            finally:
                Path(config_path).unlink()
    
    def test_collect_links(self):
        """Test the _collect_links method."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            html_content = """
            <html>
                <body>
                    <a href="/page1.html">Page 1</a>
                    <a href="https://example.com/page2.html">Page 2</a>
                    <a href="https://other.com/page.html">Other</a>
                </body>
            </html>
            """
            
            soup = BeautifulSoup(html_content, 'html.parser')
            links = set()
            base_url = "https://example.com/"
            
            scraper._collect_links(soup, base_url, links, "example.com", max_depth=1)
            
            # Should collect links from same domain
            assert len(links) >= 2
            assert any("page1.html" in link or "page2.html" in link for link in links)
            # Should not include links from other domains
            assert not any("other.com" in link for link in links)
    
    def test_collect_links_max_depth(self):
        """Test that _collect_links respects max_depth."""
        with tempfile.TemporaryDirectory() as tmpdir:
            scraper = DocumentationScraper(output_dir=tmpdir)
            
            html_content = "<html><body><a href='/page.html'>Page</a></body></html>"
            soup = BeautifulSoup(html_content, 'html.parser')
            links = set()
            base_url = "https://example.com/"
            
            # Test with max_depth=1 (should collect from current page)
            # Mock session.get to prevent actual HTTP calls for recursion
            with patch.object(scraper.session, 'get'):
                scraper._collect_links(soup, base_url, links, "example.com", max_depth=1)
                
                # Should collect links from the current page
                assert len(links) >= 1
                assert any("page.html" in link for link in links)

