#!/usr/bin/env python3
"""Run the actual WinINet transport against a loopback OpenAI-style stub."""
import argparse
from collections import deque
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
from threading import Thread


PATH = '/v1/chat/completions'
PROMPT = 'Say "hello".\nCafé'
TEXT = 'Café, citizen.'
LOOPBACK_ALIAS = 'advc-llm-loopback.test'


def response(content):
    return json.dumps({'choices': [{'message': {'role': 'assistant', 'content': content}}]}).encode('ascii')


class StubHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        if getattr(self.server, 'show_requests', False):
            super().log_message(*args)

    def do_GET(self):
        self.server.requests.append((self.path, {}, b''))
        self.reply(404, b'')

    def do_POST(self):
        size = int(self.headers.get('Content-Length', '0'))
        body = self.rfile.read(size) if 0 < size <= 64 * 1024 else b''
        self.server.requests.append((self.path, dict(self.headers.items()), body))
        if self.path != PATH:
            self.reply(404, b'')
            return
        status, body, location = self.server.scenario
        self.reply(status, body, location)

    def reply(self, status, body, location=None):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        if location:
            self.send_header('Location', location)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Oversized-body handling may close the connection early.
            pass


def compile_client(work, compiler):
    tests = Path(__file__).resolve().parent
    game = tests.parents[1] / 'CvGameCoreDLL'
    for name in ['CvLlmDiploTransport', 'CvLlmDiploEndpoint', 'CvLlmDiploJson']:
        for suffix in ['.h', '.cpp']:
            path = game / (name + suffix)
            if path.is_file():
                shutil.copy2(path, work / path.name)
    shutil.copy2(tests / 'wininet_test.cpp', work / 'wininet_test.cpp')
    # Replace only the PCH, not Windows/Winsock/WinINet or transport code.
    (work / 'CvGameCoreDLL.h').write_text(
        '#pragma once\n#define WIN32_LEAN_AND_MEAN\n#define NOMINMAX\n'
        '#ifndef _WIN32_WINNT\n#define _WIN32_WINNT 0x0500\n#endif\n'
        '#include <windows.h>\n#include <cstdio>\n#include <cstdlib>\n#include <cstring>\n')
    sources = ['CvLlmDiploTransport.cpp', 'CvLlmDiploJson.cpp', 'wininet_test.cpp']
    if Path(compiler).name.lower() in ('cl', 'cl.exe'):
        flags = ['/nologo', '/EHsc', '/W4', '/WX', '/D_CRT_SECURE_NO_WARNINGS', '/Fewininet_test.exe']
        libraries = ['wininet.lib', 'ws2_32.lib']
    else:
        flags = ['-std=c++03', '-pedantic-errors', '-Wall', '-Wextra', '-static', '-o', 'wininet_test.exe']
        libraries = ['-lwininet', '-lws2_32']
    subprocess.run([compiler] + flags + sources + libraries, cwd=work, check=True)
    return work / 'wininet_test.exe'


def run_fixture(executable, launcher, test_alias):
    env = dict(os.environ)
    # Ensure the DLL neither sends nor relies on a configured credential in local mode.
    env['ADVC_LLM_DIPLOMACY_API_KEY'] = 'local-test-token-must-not-be-sent'
    with HTTPServer(('127.0.0.1', 0), StubHandler) as server:
        server.requests = []
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            scenarios = [
                ('127.0.0.1', 200, response(TEXT), None, TEXT.encode('utf-8')),
                ('localhost', 200, response(TEXT), None, TEXT.encode('utf-8')),
                ('127.0.0.1', 307, b'', '/should-not-follow', b''),
                ('127.0.0.1', 503, response(TEXT), None, b''),
                ('127.0.0.1', 200, b'{"choices":[', None, b''),
                ('127.0.0.1', 200, response('x' * (128 * 1024)), None, b''),
            ]
            if test_alias:
                scenarios.append((LOOPBACK_ALIAS, 200, response(TEXT), None, TEXT.encode('utf-8')))
            for host, status, body, location, expected in scenarios:
                server.scenario = (status, body, location)
                server.requests.clear()
                command = ([launcher] if launcher else []) + [str(executable), host, str(server.server_port)]
                completed = subprocess.run(command, env=env, check=True, timeout=45, stdout=subprocess.PIPE)
                assert completed.stdout == expected, (host, status, completed.stdout)
                assert len(server.requests) == 1, server.requests
                path, headers, payload = server.requests[0]
                headers = {key.lower(): value for key, value in headers.items()}
                assert path == PATH, path
                assert headers['host'] == '{}:{}'.format(host, server.server_port), headers
                assert 'authorization' not in headers, headers
                assert headers['content-type'].split(';')[0] == 'application/json', headers
                package = json.loads(payload)
                assert package['model'] == 'test-model', package
                assert package['stream'] is False, package
                assert package['messages'][-1] == {'role': 'user', 'content': PROMPT}, package
        finally:
            server.shutdown()
            thread.join()


def serve_for_game(port):
    with HTTPServer(('127.0.0.1', port), StubHandler) as server:
        server.requests = deque(maxlen=1)
        server.show_requests = True
        server.scenario = (200, response('Welcome to our court, traveler.'), None)
        print('Listening on http://127.0.0.1:{}{} (Ctrl+C to stop)'.format(server.server_port, PATH), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--exe', type=Path, help='reuse a compiled wininet_test.exe')
    source.add_argument('--compiler', help='cl (default on Windows) or a MinGW C++ compiler')
    source.add_argument('--serve-only', action='store_true', help='run a loopback mock for the game; do not build a client')
    parser.add_argument('--port', type=int, default=8080, help='loopback port for --serve-only (default 8080)')
    parser.add_argument('--launcher', help='optional launcher, for example wine')
    parser.add_argument('--hosts-file-alias', action='store_true',
                        help='also test {} when mapped to 127.0.0.1'.format(LOOPBACK_ALIAS))
    args = parser.parse_args()
    if args.serve_only:
        if not 0 <= args.port <= 65535:
            parser.error('--port must be between 0 and 65535')
        serve_for_game(args.port)
        return
    if not (args.exe or args.compiler or os.name == 'nt'):
        parser.error('use a Windows Developer Command Prompt or supply a Windows compiler and launcher')
    if args.hosts_file_alias:
        try:
            addresses = {entry[4][0] for entry in socket.getaddrinfo(LOOPBACK_ALIAS, 0, socket.AF_INET)}
        except socket.gaierror:
            addresses = set()
        if addresses != {'127.0.0.1'}:
            parser.error('{} must resolve to 127.0.0.1'.format(LOOPBACK_ALIAS))
    with tempfile.TemporaryDirectory(prefix='llm-diplo-wininet-') as directory:
        executable = args.exe.resolve() if args.exe else compile_client(Path(directory), args.compiler or 'cl')
        run_fixture(executable, args.launcher, args.hosts_file_alias)
    print('WinINet transport passed loopback HTTP checks. No public endpoint was contacted.')


if __name__ == '__main__':
    main()
