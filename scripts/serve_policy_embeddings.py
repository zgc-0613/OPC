"""Serve the existing policy embedding model for the local Spring Boot companion."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Lock

from policy_vector_pilot import MODEL_NAME, PILOT, embedder, model_fingerprint, unit_vectors


class EmbeddingHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

    def log_message(self, _format, *_args):
        pass

    def send_json(self, status, payload):
        data = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path != '/health':
            self.send_error(404)
            return
        self.send_json(200, {'model': MODEL_NAME, 'dimensions': 512})

    def do_POST(self):
        if self.path != '/embed':
            self.send_error(404)
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 6000:
                raise ValueError('invalid request size')
            payload = json.loads(self.rfile.read(length))
            text = payload.get('text') if isinstance(payload, dict) else None
            if not isinstance(text, str) or not text.strip() or len(text) > 500:
                raise ValueError('invalid question')
        except (ValueError, OSError):
            self.send_json(400, {'error': 'A question of 1 to 500 characters is required'})
            return
        with self.server.model_lock:
            embeddings = list(self.server.model.embed([self.server.query_prefix + text.strip()]))
        vector = unit_vectors(self.server.np, embeddings)[0].tolist()
        self.send_json(200, {'model': MODEL_NAME, 'vector': vector})


def serve(index, cache, port):
    details = json.loads((index / 'index.json').read_text(encoding='utf-8'))
    if details['model'] != MODEL_NAME or details['model_sha256'] != model_fingerprint(cache):
        raise SystemExit('The cached model differs from the imported index')
    with ThreadingHTTPServer(('127.0.0.1', port), EmbeddingHandler) as server:
        server.model, server.np = embedder(cache)
        server.model_lock = Lock()
        server.query_prefix = details['query_prefix']
        print(f'Policy embeddings ready on 127.0.0.1:{port}', flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=55433)
    args = parser.parse_args()
    serve(PILOT / 'index-all-materials', PILOT / 'models', args.port)


if __name__ == '__main__':
    main()
