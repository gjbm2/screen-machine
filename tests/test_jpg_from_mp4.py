import pytest
import os
import shutil
import tempfile
import cv2
import numpy as np
from io import BytesIO
from flask import Flask
from PIL import Image
import urllib.parse
import functools
import http.server
import threading

from routes.generate_api import generate_api

ENDPOINT = "/api/generate/jpg_from_mp4"

@pytest.fixture
def client(tmp_path):
    """The endpoint on a test app with its own output folder (until 23 Dec 2026 these tests asked the live Flask on
    :5000 and put their video in the house's output/)."""
    app = Flask(__name__)
    app.config.update(TESTING=True, OUTPUT_DIR=str(tmp_path / "output"))
    app.register_blueprint(generate_api, url_prefix="/api")
    return app.test_client()

@pytest.fixture
def test_mp4():
    """Create a temporary test MP4 file and return its path."""
    # Create a temp file
    fd, mp4_path = tempfile.mkstemp(suffix=".mp4")
    os.close(fd)
    
    # Create a simple video with a red frame
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(mp4_path, fourcc, 25.0, (320, 240))
    
    # Create a red frame
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    frame[:, :, 2] = 255  # Red in BGR
    
    # Write a few frames
    for _ in range(5):
        out.write(frame)
    
    out.release()
    
    # Return path as string
    yield mp4_path
    
    # Cleanup
    if os.path.exists(mp4_path):
        os.unlink(mp4_path)

@pytest.fixture
def external_mp4_url(test_mp4):
    """The test MP4 served over HTTP by a throwaway server on this machine (it was a fixed address on the old server,
    which stopped answering, so these tests failed with the endpoint's 500 on a download timeout)."""
    folder, name = os.path.split(test_mp4)
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=folder)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}/{name}"
    httpd.shutdown()
    httpd.server_close()

class TestJpgFromMp4:
    """Test suite for jpg_from_mp4 endpoint."""
    
    def is_valid_jpeg(self, data):
        """Check if data is a valid JPEG image."""
        try:
            img = Image.open(BytesIO(data))
            return img.format == 'JPEG'
        except Exception:
            return False
    
    def test_local_file_path(self, client, test_mp4):
        """Test the endpoint with a local file path."""
        response = client.get(ENDPOINT, query_string={"file": test_mp4})
        
        assert response.status_code == 200
        assert response.headers.get('Content-Type', '').startswith('image/jpeg')
        assert self.is_valid_jpeg(response.data)
    
    def test_external_url(self, client, external_mp4_url):
        """Test the endpoint with an external URL."""
        response = client.get(ENDPOINT, query_string={"file": external_mp4_url})
        
        assert response.status_code == 200
        assert response.headers.get('Content-Type', '').startswith('image/jpeg')
        assert self.is_valid_jpeg(response.data)
    
    def test_output_path(self, client, test_mp4, tmp_path):
        """Test the endpoint with a path in /output/ format."""
        output_dir = tmp_path / "output"
        output_dir.mkdir()
        shutil.copy(test_mp4, output_dir / "test_output.mp4")
        response = client.get(ENDPOINT, query_string={"file": "/output/test_output.mp4"})

        assert response.status_code == 200
        assert response.headers.get('Content-Type', '').startswith('image/jpeg')
        assert self.is_valid_jpeg(response.data)
    
    def test_missing_file_param(self, client):
        """Test the endpoint with a missing file parameter."""
        response = client.get(ENDPOINT)
        assert response.status_code == 400
    
    def test_nonexistent_file(self, client):
        """Test the endpoint with a nonexistent file."""
        response = client.get(ENDPOINT, query_string={"file": "/nonexistent/path.mp4"})
        assert response.status_code == 404
    
    def test_url_parameter_encoding(self, client, external_mp4_url):
        """Test the endpoint with a URL parameter that needs encoding."""
        encoded_url = urllib.parse.quote_plus(external_mp4_url)
        response = client.get(f"{ENDPOINT}?file={encoded_url}")
        
        assert response.status_code == 200
        assert response.headers.get('Content-Type', '').startswith('image/jpeg')
        assert self.is_valid_jpeg(response.data)
