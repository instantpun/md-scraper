"""Tests for the CLI interface."""

import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import yaml

# Import after conftest.py sets up the path
from scraper import main


class TestCLI:
    """Test cases for the CLI interface."""
    
    def test_main_valid_config(self, capsys):
        """Test main function with a valid config file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a temporary config file
            config_data = {
                'urls': [
                    'https://example.com/page.html'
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
                
                # Mock requests.Session
                with patch('scraper.requests.Session') as mock_session_class:
                    mock_session = Mock()
                    mock_session.get.return_value = mock_response
                    mock_session.headers = {}
                    mock_session_class.return_value = mock_session
                    
                    # Mock sys.argv
                    test_args = ['scraper.py', config_path]
                    with patch.object(sys, 'argv', test_args):
                        main()
                    
                    # Check that output was generated
                    captured = capsys.readouterr()
                    assert "Found" in captured.out or "Downloading" in captured.out
            finally:
                Path(config_path).unlink()
    
    def test_main_missing_config_file(self, capsys):
        """Test main function with a non-existent config file."""
        test_args = ['scraper.py', 'nonexistent.yaml']
        with patch.object(sys, 'argv', test_args):
            with pytest.raises(SystemExit):
                main()
            
            captured = capsys.readouterr()
            assert "not found" in captured.err.lower()
    
    def test_main_custom_output_dir(self, capsys):
        """Test main function with custom output directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_data = {'urls': ['https://example.com/page.html']}
            
            with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
                yaml.dump(config_data, f)
                config_path = f.name
            
            try:
                html_content = "<html><body>Test</body></html>"
                mock_response = Mock()
                mock_response.content = html_content.encode()
                mock_response.status_code = 200
                mock_response.raise_for_status = Mock()
                
                with patch('scraper.requests.Session') as mock_session_class:
                    mock_session = Mock()
                    mock_session.get.return_value = mock_response
                    mock_session.headers = {}
                    mock_session_class.return_value = mock_session
                    
                    custom_output = str(Path(tmpdir) / "custom_output")
                    test_args = ['scraper.py', config_path, '-o', custom_output]
                    with patch.object(sys, 'argv', test_args):
                        main()
                    
                    # Check that custom output directory was used
                    assert Path(custom_output).exists()
            finally:
                Path(config_path).unlink()
    
    def test_main_invalid_config(self, capsys):
        """Test main function with invalid config file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write("invalid: yaml: content: [")
            config_path = f.name
        
        try:
            test_args = ['scraper.py', config_path]
            with patch.object(sys, 'argv', test_args):
                with pytest.raises(SystemExit):
                    main()
        finally:
            Path(config_path).unlink()

