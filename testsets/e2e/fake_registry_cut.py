#!/usr/bin/env python3
'''
A registry that loses the connection part way through a layer: enough of the
registry v2 API for "docker pull" to start, then the layer download is cut.
Listens on 127.0.0.1 only.   fake_registry_cut.py <port> <logfile>

To see how a start handles a download that fails part way: copy a lab under a new
name (so that its images are not local), give its start.config "REGISTRY localhost:<port>",
set TEST_REGISTRY in config/labtainer.config to localhost with another port (so that the
image is looked up with plain http on localhost), and start the lab.
'''
import hashlib, json, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LAYER_SIZE = 40 * 1024 * 1024
layer_digest = 'sha256:' + hashlib.sha256(b'a layer that never arrives').hexdigest()
config = json.dumps({'architecture': 'amd64', 'os': 'linux', 'created': '2026-01-01T00:00:00Z',
                     'config': {'User': 'ubuntu', 'Labels': {}}, 'container_config': {'User': 'ubuntu', 'Labels': {}},
                     'rootfs': {'type': 'layers', 'diff_ids': ['sha256:' + hashlib.sha256(b'diff').hexdigest()]}}).encode()
config_digest = 'sha256:' + hashlib.sha256(config).hexdigest()
MT = 'application/vnd.docker.distribution.manifest.v2+json'
manifest = json.dumps({'schemaVersion': 2, 'mediaType': MT,
                       'config': {'mediaType': 'application/vnd.docker.container.image.v1+json', 'size': len(config), 'digest': config_digest},
                       'layers': [{'mediaType': 'application/vnd.docker.image.rootfs.diff.tar.gzip', 'size': LAYER_SIZE, 'digest': layer_digest}]}).encode()
manifest_digest = 'sha256:' + hashlib.sha256(manifest).hexdigest()
logf = open(sys.argv[2], 'a')

class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, fmt, *args):
        logf.write('%s %s\n' % (time.strftime('%H:%M:%S'), fmt % args)); logf.flush()
    def send(self, body, ctype, extra=None, head=False):
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Docker-Distribution-Api-Version', 'registry/2.0')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if not head:
            self.wfile.write(body)
    def handle_any(self, head):
        p = self.path
        if p in ('/v2/', '/v2'):
            return self.send(b'{}', 'application/json', head=head)
        if '/manifests/' in p:
            return self.send(manifest, MT, {'Docker-Content-Digest': manifest_digest}, head=head)
        if p.endswith('/blobs/' + config_digest):
            return self.send(config, 'application/octet-stream', {'Docker-Content-Digest': config_digest}, head=head)
        if p.endswith('/blobs/' + layer_digest):
            self.send_response(200)
            self.send_header('Content-Type', 'application/octet-stream')
            self.send_header('Content-Length', str(LAYER_SIZE))
            self.end_headers()
            if not head:
                self.wfile.write(b'\0' * (1024 * 1024)); self.wfile.flush()
                time.sleep(1)
                logf.write('%s CUT the connection 1 MB into the layer\n' % time.strftime('%H:%M:%S')); logf.flush()
                self.close_connection = True
                self.connection.close()
            return
        self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers()
    def do_GET(self):
        self.handle_any(False)
    def do_HEAD(self):
        self.handle_any(True)

ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
