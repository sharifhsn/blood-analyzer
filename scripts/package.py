"""Build release archives from tested server directories and pin their hashes."""
import hashlib, json, pathlib, shutil, subprocess, sys

root = pathlib.Path(__file__).resolve().parents[1]
release = root/'release'
targets = ('darwin-arm64', 'linux-x64')
hashes = {}
for name in targets:
    if sys.argv[1:] and name not in sys.argv[1:]:
        continue
    src = release/name
    assert (src/'std-store/sysroot.k2').is_file() and (src/'blood').is_file()
    for file in ('LICENSE', 'THIRD-PARTY-NOTICES.md', 'UNICODE-LICENSE.txt', 'scripts/blood-analyzer'):
        shutil.copy(root/file, src)
    files = ['blood', 'blood-analyzer', 'std-store', 'LICENSE', 'THIRD-PARTY-NOTICES.md', 'UNICODE-LICENSE.txt']
    dest = release/f'blood-analyzer-{name}.tar.gz'
    with dest.open('wb') as f:
        tar = subprocess.Popen(['tar','--sort=name','--mtime=@0','--owner=0','--group=0',
            '--numeric-owner','--mode=u=rwX,go=rX','-cf','-',*files],cwd=src,stdout=subprocess.PIPE)
        subprocess.run(['gzip','-n','-3'],stdin=tar.stdout,stdout=f,check=True)
        assert tar.wait() == 0
    hashes[name] = hashlib.sha256(dest.read_bytes()).hexdigest()
    print(name,hashes[name])
if len(hashes)==len(targets):
    (root/'vscode/servers.json').write_text(json.dumps(hashes,indent=2)+'\n')
    s = (root/'scripts/install.sh.in').read_text()
    for name, digest in hashes.items():
        s = s.replace('@'+name+'@',digest)
    out = root/'scripts/install.sh'
    out.write_text(s)
    out.chmod(0o755)
