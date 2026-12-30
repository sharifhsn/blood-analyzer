"""Small synchronous stdio LSP client for public, reproducible checks."""
from pathlib import Path
import json, os, subprocess, time, signal

class Client:
    def __init__(self, exe, root, legacy=False, command=('lsp',)):
        self.exe = Path(exe).resolve()
        self.root = Path(root).resolve()
        self.legacy = legacy
        self.command = [] if legacy else list(command)
        self.out = []
        self.id = 0

    def __enter__(self):
        self.p = subprocess.Popen([self.exe] + self.command,
            cwd=self.root,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        return self

    def __exit__(self,*error):
        try:
            if error[0] is None:
                self.ask('shutdown',None)
                self.send('exit',None)
                self.p.stdin.close()
                self.p.wait(timeout=5)
                assert self.p.returncode == 0
        finally:
            if self.p.poll() is None:
                self.p.kill()
                self.p.wait()

    def send(self, method, params, num=None):
        obj=dict(jsonrpc='2.0',method=method,params=params)
        if num is not None:obj['id']=num
        b=json.dumps(obj,ensure_ascii=False).encode()
        self.p.stdin.write(f'Content-Length: {len(b)}\r\n\r\n'.encode()+b)
        self.p.stdin.flush()

    def read(self):
        size=None
        while True:
            line=self.p.stdout.readline()
            if not line:raise RuntimeError('Language server exited')
            if not line.strip():break
            key,val=line.decode().split(':',1)
            if key.lower()=='content-length':size=int(val)
        if not size or size>64000000:raise ValueError('Bad LSP frame')
        return json.loads(self.p.stdout.read(size))

    def ask(self, method, params):
        self.id+=1
        self.send(method,params,self.id)
        while True:
            d=self.read()
            if d.get('id')==self.id:
                if 'error' in d:raise RuntimeError((method,d['error']))
                return d['result']
            if d.get('method')=='textDocument/publishDiagnostics':
                self.out.append(d['params'])

    def start(self, source, capabilities=None, options=None):
        self.doc={'uri':(self.root/'main.blood').as_uri()}
        init=self.ask('initialize',dict(processId=os.getpid(),rootUri=self.root.as_uri(),
            workspaceFolders=[dict(uri=self.root.as_uri(),name='demo')],capabilities=capabilities or {},
            **({'initializationOptions':options} if options is not None else {})))
        self.cap=init['capabilities']
        self.send('initialized',{})
        self.version=1
        self.send('textDocument/didOpen',dict(textDocument={**self.doc,'text':source,'languageId':'blood','version':1}))

    def change(self,source):
        self.version+=1
        self.send('textDocument/didChange',dict(textDocument={**self.doc,'version':self.version},contentChanges=[dict(text=source)]))

    def query(self,method,line,col,**extra):
        return self.ask('textDocument/'+method,dict(textDocument=self.doc,position=dict(line=line,character=col),**extra))

def fixture(root, src):
    (root/'package.blood').write_text('Package { name: "demo" }\n')
    (root/'main.blood').write_text(src)
