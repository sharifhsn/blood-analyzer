"""Exercise Blood Analyzer in a temporary workspace."""
import json, os, pathlib, signal, subprocess, tempfile
home=pathlib.Path.home()
blood=pathlib.Path(os.environ.get('BLOOD_SEED',home/'.blood/bin/blood')).resolve()
server=pathlib.Path(os.environ.get('BLOOD_LSP',blood)).resolve()
encoding=os.environ.get('LSP_ENCODING','utf-16')
signal.alarm(int(os.environ.get("CHECK_SECONDS",240)))
with tempfile.TemporaryDirectory(prefix='blood-vscode-') as tmp:
    root=pathlib.Path(tmp).resolve()/'demo'
    subprocess.run([blood,'new','demo'],cwd=tmp,check=True,stdout=subprocess.DEVNULL)
    file=root/'main.blood'
    text=file.read_text()
    doc={'uri':file.as_uri()}
    other=root/'peer.blood'
    peer='''namespace demo
pub struct Point { pub width: u64 }
pub fn Point.size(p: Point) -> u64 { p.width }
pub fn make_point() -> Point { Point { width: 1 } }
pub fn tiny() -> u16 { 3 }
pub fn from_peer() -> str { greet() }
'''
    other.write_text(peer)
    (root/'unrelated.blood').write_text('''namespace unrelated
pub fn greet() -> str { "greet" }
pub fn different() -> str { greet() }
''')
    command=[str(server),'lsp']
    p=subprocess.Popen(command,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=None)
    def send(method,params,num=None,flush=True):
        d={'jsonrpc':'2.0','method':method,'params':params}
        if num:d['id']=num
        buf=json.dumps(d).encode()
        p.stdin.write(f'Content-Length: {len(buf)}\r\n\r\n'.encode()+buf)
        if flush:p.stdin.flush()
    published=[]
    def receive(num=None,version=None):
        while True:
            headers={}
            while True:
                line=p.stdout.readline()
                if not line: raise RuntimeError(p.poll())
                if not line.strip():break
                k,v=line.decode().strip().split(':',1)
                headers[k.lower()]=v.strip()
            r=json.loads(p.stdout.read(int(headers['content-length'])))
            if r.get('method')=='textDocument/publishDiagnostics':
                published.append(r['params'])
            if num and r.get('id')==num:
                if 'error' in r: raise RuntimeError(r['error'])
                return r['result']
            if version and r.get('method')=='textDocument/publishDiagnostics' and r['params'].get('version')==version:
                return r['params']['diagnostics']
    try:
        send('initialize',dict(processId=os.getpid(),rootUri=root.as_uri(),capabilities={'general':{'positionEncodings':[encoding]}},workspaceFolders=[dict(uri=root.as_uri(),name='demo')]),1)
        caps=receive(1)['capabilities']
        print(server,encoding,caps,flush=True)
        assert caps['positionEncoding']==encoding
        assert '.' in caps['completionProvider']['triggerCharacters'] and caps['referencesProvider']
        assert caps.get('inlayHintProvider')
        send('initialized',{})
        send('textDocument/didOpen',dict(textDocument={**doc,'text':text,'languageId':'blood','version':1}))
        position=dict(textDocument=doc,position={'line':7,'character':30})
        send('textDocument/definition',position,2)
        result=receive(2)
        if isinstance(result,list):result=result[0]
        assert result['uri']==doc['uri'] and result['range']['start']['line']==2
        send('textDocument/hover',position,3)
        hover=receive(3)
        assert 'greet() -> str' in str(hover)
        print('Official definition and hover verified',flush=True)
        send('textDocument/documentSymbol',{'textDocument':doc},2)
        symbols=receive(2)
        print('outline',[i['name'] for i in symbols],flush=True)
        assert any(i['name']=='greet' for i in symbols)
        for ver,t in [(2,text.replace('"hello from demo\\n"','true',1)),(3,text)]:
            send('textDocument/didChange',dict(textDocument={**doc,'version':ver},contentChanges=[{'text':t}]))
            d=receive(version=ver)
            print('diagnostics',ver,[i['message'] for i in d],flush=True)
            if ver==2: assert any(i['code']=='type_mismatch' for i in d)
            else: assert not d
        def change(ver,source):
            send('textDocument/didChange',dict(textDocument={**doc,'version':ver},contentChanges=[{'text':source}]))
        def pos(source,index):
            prefix=source[:index].split('\n')
            last=prefix[-1]
            units=len(last.encode('utf-16-le'))//2 if encoding=='utf-16' else len(last.encode())
            return dict(line=len(prefix)-1,character=units)
        def query(kind,source,index,**args):
            send('textDocument/'+kind,dict(textDocument=doc,position=pos(source,index),**args),10)
            return receive(10)
        def refs(source,index,include=False):
            result=query('references',source,index,context=dict(includeDeclaration=include))
            return sorted((r['uri'],r['range']['start']['line'],r['range']['start']['character'],
                           r['range']['end']['character']) for r in result)
        def loc(source,index,length,uri=file.as_uri()):
            start=pos(source,index)
            return (uri,start['line'],start['character'],start['character']+length)
        def labels(source,index):
            result=query('completion',source,index,context=dict(triggerKind=1))
            names=[i['label'] for i in result]
            assert len(names)==len(set(names)),names
            return set(names)
        operations=query('completion',text,text.index('write_out')+2,context=dict(triggerKind=1))
        items={item['label']:item for item in operations}
        assert len(items)==len(operations)
        for name,phrase in [
            ('write_out','standard output'),
            ('write_err_bytes','standard error'),
            ('write_err_bytes_no_sigpipe','SIGPIPE'),
            ('write_out_or_broken_pipe','BrokenPipe')
        ]:
            item=items[name]
            docs=item.get('documentation',{})
            print(name,item.get('detail'),docs.get('value','')[:110],flush=True)
            assert name+'(' in item['detail'] and 'IoError' in item['detail'],item
            assert docs.get('kind')=='markdown' and phrase in docs['value'],item
        print('Verified Stdio completion signatures and Markdown',flush=True)
        decl=text.index('greet')
        call=text.index('greet()',decl+1)
        calls=sorted([loc(text,call,5),loc(text,text.rindex('greet()'),5),
                      loc(peer,peer.index('greet()'),5,other.as_uri())])
        actual=refs(text,decl)
        assert actual==calls,(actual,calls)
        assert refs(text,call+2,True)==sorted(calls+[loc(text,decl,5)])
        assert not refs(text,text.index('hello'))
        assert not refs(text,text.index('write_out(')+9)
        print('Cross-file identity and declaration filtering verified',flush=True)
        extra='''

// greet()
pub fn sample(point: Point, value: u64) -> u64 {
    let local = value
    if true {
        let local = point.size()
        let _ = local
    }
    let _ = "🌱 greet()"; let _ = greet()
    local + value
}
'''
        src=text+extra
        change(4,src)
        local=src.index('local')
        inner=src.index('local',local+1)
        use=src.index('local',inner+1)
        last=src.rindex('local')
        for a,b in [(local,last),(inner,use)]:
            actual=refs(src,b+1,True)
            assert actual==sorted([loc(src,a,5),loc(src,b,5)]),(actual,a,b)
            assert refs(src,a)==[loc(src,b,5)]
        assert refs(src,src.index('size('),True)==sorted([
            loc(src,src.index('size('),4),loc(peer,peer.index('size('),4,other.as_uri())])
        assert refs(src,src.index('Point'),True)==sorted([
            loc(src,src.index('Point'),5),loc(peer,peer.index('Point'),5,other.as_uri()),
            loc(peer,peer.index('Point)',peer.index('size(')),5,other.as_uri()),
            loc(peer,peer.index('Point { Point'),5,other.as_uri()),loc(peer,peer.rindex('Point'),5,other.as_uri())])
        param=src.index('value')
        actual=refs(src,param+1,True)
        assert actual==sorted([loc(src,n,5) for n in [param,src.index('value',param+1),src.rindex('value')]]),actual
        assert refs(src,decl)==sorted(calls+[loc(src,src.rindex('greet()'),5)])
        assert not refs(src,src.index('// greet')+4)
        assert not refs(src,src.index('🌱 greet')+3)
        assert 'local' in labels(src,last+2)
        assert 'local' not in labels(src,src.index('value\n'))
        assert 'local' not in labels(src,call)
        assert {'point','local','value','greet','Point','from_peer'} <= labels(src,last),labels(src,last)
        assert not labels(src,src.index('// greet')+5)
        print('Scoped locals, unsaved calls, Unicode and completion verified',flush=True)
        tail=src[:last]+'point.'
        change(5,tail)
        members=labels(tail,len(tail))
        assert {'width','size'} <= members and 'greet' not in members,members
        # A damaged declaration must not leave stale edges or hide valid callers.
        assert refs(tail,decl)==calls,refs(tail,decl)
        assert not refs(tail,local)
        change(6,tail+'wi')
        assert labels(tail+'wi',len(tail)+2)=={'width'}
        string_tail=src[:last]+'let message: str = "hello"\n    message.'
        change(7,string_tail)
        methods=labels(string_tail,len(string_tail))
        assert {'len','byte','trim'} <= methods,methods
        change(8,text)
        assert refs(text,decl)==calls
        send('textDocument/didOpen',dict(textDocument={'uri':other.as_uri(),'text':peer.replace('greet()', '"ok"'),'languageId':'blood','version':1}))
        assert refs(text,decl)==[c for c in calls if c[0]==file.as_uri()]
        send('textDocument/didClose',dict(textDocument={'uri':other.as_uri()}))
        assert refs(text,decl)==calls
        print('Incomplete input, dot members and peer overlay recovery verified',flush=True)
        def hints(source,start=0,end=None):
            send('textDocument/inlayHint',dict(textDocument=doc,
                 range=dict(start=pos(source,start),end=pos(source,len(source) if end is None else end))),31)
            result=receive(31)
            assert all(item['kind'] in (1,2) for item in result),result
            return [(item['position'],item['label']) for item in result if item['kind']==1]
        def after(source,name):
            return source.index('let '+name+' =')+4+len(name)
        sample=text+'''
pub fn identity<T: Copy>(value: T) -> T { value }
pub fn inferred() -> u64 {
    let _ = "🌱"; let message = greet()
    let length = message.len()
    let typed: u64 = 7
    let point = make_point()
    let number = tiny()
    let pair = (tiny(), true)
    let list = Vec.new<u64>()
    let generic = identity(9u32)
    let _ = list
    let _ = generic
    if true {
        let number = false
        let _ = number
    }
    let _ = number
    let _ = pair
    length + typed + point.width
}
'''
        change(9,sample)
        got=hints(sample)
        print('Inferred hints',got,flush=True)
        expected=[(pos(sample,after(sample,name)),': '+ty) for name,ty in [
            ('message','str'),('length','u64'),('point','Point'),('number','u16'),('pair','(u16, bool)'),
            ('list','Vec<u64>'),('generic','u32')]]
        expected.append((pos(sample,sample.rindex('let number')+len('let number')),': bool'))
        assert got==expected,(got,expected)
        def binding(source,use,decl,name,sig,kind):
            def span(i):
                return dict(start=pos(source,i),end=pos(source,i+len(name)))
            loc=query('definition',source,use+1)
            assert loc==dict(uri=file.as_uri(),range=span(decl)),loc
            for offset in (use,decl):
                card=query('hover',source,offset+1)
                assert card['range']==span(offset),card
                body=card['contents']['value']
                assert sig in body and kind in body and f"Line {pos(source,decl)['line']+1}" in body,body
            return body
        outer=sample.index('number = tiny')
        inner=sample.index('number = false')
        assert '1 read' in binding(sample,sample.rindex('number'),outer,'number','let number: u16','Inferred')
        binding(sample,sample.index('number\n',inner),inner,'number','let number: bool','Inferred')
        binding(sample,sample.index('message.len'),sample.index('message ='),'message','let message: str','Inferred')
        binding(sample,sample.index('typed +'),sample.index('typed:'),'typed','let typed: u64','Local')
        binding(sample,sample.index('point.width'),sample.index('point ='),'point','let point: Point','Inferred')
        binding(sample,sample.index('{ value }')+2,sample.index('value: T'),'value','value: T','Parameter')
        assert query('definition',sample,sample.index('🌱')) is None
        left,right=after(sample,'length'),after(sample,'number')
        assert hints(sample,left,right)==expected[1:3]
        assert hints(sample,left,left)==[]
        assert hints(sample)==expected
        send('textDocument/didOpen',dict(textDocument={'uri':other.as_uri(),'text':peer,
             'languageId':'blood','version':1}))
        assert hints(sample)==expected
        send('textDocument/didChange',dict(textDocument={'uri':other.as_uri(),'version':2},
             contentChanges=[{'text':peer.replace('u16','u32')}]))
        assert hints(sample)==[(p,label.replace('u16','u32')) for p,label in expected]
        binding(sample,sample.rindex('number'),outer,'number','let number: u32','Inferred')
        send('textDocument/didClose',dict(textDocument={'uri':other.as_uri()}))
        assert hints(sample)==expected
        broken=sample+'\npub fn unfinished() {'
        change(10,broken)
        assert hints(broken)==expected
        change(11,sample)
        assert hints(sample)==expected
        assert set(caps['signatureHelpProvider']['triggerCharacters']) >= {'(',','}
        assert caps['documentHighlightProvider'] and caps['renameProvider']['prepareProvider']
        assert 'quickfix' in caps['codeActionProvider']['codeActionKinds']
        legend=caps['semanticTokensProvider']['legend']
        def request(kind,**options):
            send('textDocument/'+kind,dict(textDocument=doc,**options),41)
            return receive(41)
        def region(source,start,end):
            return dict(start=pos(source,start),end=pos(source,end))
        def tokens(source,span=None):
            reply=request('semanticTokens/range',range=span) if span else request('semanticTokens/full')
            data=reply['data']
            assert len(data)%5==0
            result={}
            line=col=0
            for n in range(0,len(data),5):
                dl,dc,length,kind,mods=data[n:n+5]
                line+=dl
                col=dc if dl else col+dc
                assert length>0 and (line,col) not in result
                result[line,col]=(length,legend['tokenTypes'][kind],
                    {key for bit,key in enumerate(legend['tokenModifiers']) if mods&(1<<bit)})
            return result
        def apply(source,edits):
            offsets={(p['line'],p['character']):i for i in range(len(source)+1) for p in [pos(source,i)]}
            def at(p): return offsets[p['line'],p['character']]
            limit=len(source)
            for edit in sorted(edits,key=lambda e:at(e['range']['start']),reverse=True):
                a,b=map(at,[edit['range']['start'],edit['range']['end']])
                assert a<=b<=limit
                source=source[:a]+edit['newText']+source[b:]
                limit=a
            return source
        def refused(source,index,name):
            try: result=query('rename',source,index,newName=name)
            except RuntimeError as exc:
                assert exc.args[0]['code'] in (-32803,-32602),exc
                return
            assert result is None,result
        def fixes(source,start,end,only='quickfix'):
            return request('codeAction',range=region(source,start,end),context=dict(diagnostics=[],only=[only]))
        rename=query('rename',sample,sample.index('let number')+5,newName='quantity')['changes']
        assert set(rename)=={file.as_uri()} and len(rename[file.as_uri()])==2,rename
        renamed=apply(sample,rename[file.as_uri()])
        assert 'let quantity = tiny()' in renamed and 'let number = false' in renamed and 'let _ = quantity' in renamed
        refused(sample,sample.index('let number')+5,'length')
        refused(sample,sample.index('let number')+5,'fn')
        assert query('prepareRename',sample,sample.index('🌱')) is None
        assert query('prepareRename',sample,sample.index('write_out')) is None
        assert query('prepareRename',sample,decl)==region(sample,decl,decl+5)
        workspace=query('rename',sample,call,newName='welcome')['changes']
        assert set(workspace)=={file.as_uri(),other.as_uri()},workspace
        assert apply(sample,workspace[file.as_uri()])==sample.replace('greet()', 'welcome()')
        assert apply(peer,workspace[other.as_uri()])==peer.replace('greet()', 'welcome()')
        print('Verified local and cross-file rename with shadowing, reserved names and collisions',flush=True)
        code=text+'''
/// Adds two numbers.
pub fn sum(left: u64, right: u64) -> u64 { left + right }
pub fn exercise(p: Point) -> u64 {
    let _ = "🌱"; let total = sum(10, sum(20, 30))
    total = total + p.size()
    // total here is a comment
    let _ = "total"
    total
}
'''
        change(12,code)
        first=code.index('total')
        write=code.index('total = total')
        read=code.index('total + p')
        last=code.rindex('total')
        colors=tokens(code)
        def style(i):
            p=pos(code,i)
            return colors[p['line'],p['character']]
        assert style(first)==(5,'variable',{'declaration'}),colors
        assert style(write)==(5,'variable',{'modification'})
        assert style(read)==(5,'variable',set())
        assert style(code.index('left:'))[1]=='parameter'
        assert style(code.index('sum(10'))[1]=='function'
        assert style(code.index('size()'))[1]=='method'
        assert style(code.index('Point'))[1]=='struct'
        subset=tokens(code,region(code,write,read))
        assert list(subset.values())==[style(write)],subset
        card=binding(code,read,first,'total','let total: u64','Inferred')
        assert '2 reads' in card and '1 write' in card,card
        binding(code,code.index('p.size'),code.index('p: Point'),'p','p: Point','Parameter')
        point=code.index('Point')
        kinds=query('typeDefinition',code,code.index('p.size'))
        assert [(k['uri'],k['range']) for k in kinds]==[(other.as_uri(),region(peer,peer.index('Point'),peer.index('Point')+5))],kinds
        assert query('implementation',code,point)==[]
        send('textDocument/selectionRange',dict(textDocument=doc,positions=[pos(code,code.index('p.size')+3)]),43)
        grown=receive(43)[0]
        assert grown['range']==region(code,code.index('p.size')+2,code.index('p.size')+6),grown
        assert grown['parent']['range']['start']==pos(code,code.index('p.size')),grown
        called=query('prepareCallHierarchy',code,code.index('sum(10'))
        assert [c['name'] for c in called]==['sum'],called
        send('callHierarchy/incomingCalls',dict(item=called[0]),42)
        callers=receive(42)
        assert [(c['from']['name'],len(c['fromRanges'])) for c in callers]==[('exercise',2)],callers
        print('Verified local and parameter and type definitions, checked hover and usage counts',flush=True)
        highlights=query('documentHighlight',code,read+2)
        assert [(h['range'],h['kind']) for h in highlights]==[
            (region(code,i,i+5),kind) for i,kind in [(first,3),(write,3),(read,2),(last,2)]],highlights
        assert not query('documentHighlight',code,code.index('// total')+4)
        print('Verified semantic token legend, ranges, Unicode, read/write highlighting and comments',flush=True)
        sig=query('signatureHelp',code,code.index('30'))
        assert sig['activeParameter']==1 and 'Adds two numbers' in sig['signatures'][0]['documentation']['value'],sig
        assert [p['label'] for p in sig['signatures'][0]['parameters']]==['left: u64','right: u64']
        op=query('signatureHelp',code,code.index('write_out(')+len('write_out('))
        assert 'standard output' in op['signatures'][0]['documentation']['value'],op
        parameters=request('inlayHint',range=region(code,first,write))
        assert [(h['position'],h['label'].strip()) for h in parameters if h['kind']==2]==[
            (pos(code,code.index(arg)),label) for arg,label in [('10','left:'),('sum(20','right:'),('20','left:'),('30','right:')]],parameters
        partial=code[:code.index('sum(10')]+'sum(sum(1, 2), '
        change(13,partial)
        sig=query('signatureHelp',partial,len(partial))
        assert sig['activeParameter']==1 and 'sum(' in sig['signatures'][0]['label'],sig
        refused(partial,decl,'welcome')
        print('Verified signature help, nested calls, service docs, parameter hints and incomplete input',flush=True)
        spare=code.replace('    total = total','    let spare: u64 = 42\n    total = total')
        change(14,spare)
        start=spare.index('spare')
        actions=fixes(spare,start,start+5)
        assert len(actions)==1 and actions[0]['kind']=='quickfix',actions
        assert not fixes(spare,start,start+5,'refactor')
        assert not fixes(spare,0,2)
        fixed=apply(spare,actions[0]['edit']['changes'][file.as_uri()])
        assert fixed==spare.replace('spare','_spare')
        change(15,fixed)
        assert not fixes(fixed,start,start+6)
        obsolete=code.replace('let total','let mut total')
        change(16,obsolete)
        at=obsolete.index('mut total')
        actions=fixes(obsolete,0,1,'source.fixAll')
        assert [a['kind'] for a in actions]==['source.fixAll.blood'],actions
        assert 'let mut' not in apply(obsolete,actions[0]['edit']['changes'][file.as_uri()])
        actions=fixes(obsolete,at,at+3)
        assert len(actions)==1 and apply(obsolete,actions[0]['edit']['changes'][file.as_uri()])==code,(actions,published[-1:])
        change(17,code)
        assert not fixes(code,0,len(code)),published[-1:]
        print('Verified live compiler and lint quick fixes, edit application and stale fix clearing',flush=True)
        loop=text+'''
pub fn inspect(mut count: u64) -> u64 {
    let (amount, step) = (4u64, 2u64)
    for index in 0..amount {
        count = count + step + index
    }
    count
}
'''
        change(18,loop)
        for word in ('index','amount','step'):
            binding(loop,loop.rindex(word),loop.index(word),word,word+': u64','Local')
        card=binding(loop,loop.rindex('count'),loop.index('count'),'count','mut count: u64','Parameter')
        assert '2 reads' in card and '1 write' in card,card
        print('Verified loop and tuple declarations and mutable parameter',flush=True)
        conditional=text+'''
pub fn choose(maybe: Option<Point>, enabled: bool) -> u64 {
    let outer = "🍃"; let fallback = outer.len()
    if maybe is .Some(found) && found.width > 0 {
        let selected = found.size()
        if enabled { selected } else { fallback }
    } else if enabled {
        let alternate = make_point()
        alternate.width
    } else {
        fallback
    }
}
pub fn guarded(maybe: Option<Point>) -> u64 {
    match maybe {
        .Some(entry) if entry.width > 0 => entry.size()
        _ => 0
    }
}
'''
        change(19,conditional)
        for name in ('found','entry'):
            start=conditional.index(name)
            guard=conditional.index(name+'.width')
            use=conditional.index(name+'.size')
            assert '2 reads' in binding(conditional,use,start,name,name+': Point','Local')
            assert refs(conditional,guard,True)==sorted(loc(conditional,i,len(name)) for i in (start,guard,use))
            assert len(query('documentHighlight',conditional,guard))==3
            assert name in labels(conditional,guard+2)
            assert {'width','size'} <= labels(conditional,guard+len(name)+1)
            assert query('prepareRename',conditional,use)==region(conditional,use,use+len(name))
            edits=query('rename',conditional,use,newName='captured')['changes']
            assert apply(conditional,edits[file.as_uri()])==conditional.replace(name,'captured')
            locpos=pos(conditional,start)
            assert 'declaration' in tokens(conditional)[locpos['line'],locpos['character']][2]
        assert 'found' not in labels(conditional,conditional.index('alternate.width'))
        assert 'selected' not in labels(conditional,conditional.rindex('fallback'))
        assert (pos(conditional,after(conditional,'selected')),': u64') in hints(conditional)
        assert labels(conditional,conditional.index('.Some(found)')+1)=={'None','Some'}
        assert 'width' in labels(conditional,conditional.index('alternate.width')+10)
        prefix=text+"""
pub enum Choice<T> { Pick { value: T }, Skip }
pub fn inspect(ready: bool, input: Option<Point>, choice: Choice<Point>) {
    let seed = "🍃"; """
        for version,(body,include,exclude) in enumerate([
            ('if rea',{'ready'},set()),
            ('if ready { } else if (input is .So',{'Some'},{'None'}),
            ('if input is .Some(found) && found.',{'width','size'},{'greet'}),
            ('if input is .Some(found) || fo',set(),{'found'}),
            ('if !(input is .Some(found)) || fo',{'found'},set()),
            ('if input is .Some(found) { } else { fo',set(),{'found'}),
            ('if ready { let p = make_point()\n if p.w',{'width'},{'size'}),
            ('if ready { let msg = if ready { seed } else { "ok" }\n msg.tr',{'trim'},set()),
            ('while input is .Some(found) { if found.',{'size','width'},set()),
            ('match input { .Some(found) if fo',{'found'},set()),
            ('match choice { .',{'Pick','Skip'},{'Some'}),
            ('if choice is .Pick(point) && point.',{'width','size'},set()),
            ('if ready { std.sys.Stdio.wr',{'write_out','write_err_bytes'},set()),
            ('match choice { .Skip => 0\n .',{'Pick'},{'Some','Skip'}),
            ('match choice { .Skip if ready => 0\n .',{'Pick','Skip'},{'Some'}),
            ('if make_point().',{'width','size'},set()),
            ('if ready { if greet().tr',{'trim'},set()),
            ('if (if ready { make_point() } else { make_point() }).',{'width','size'},set()),
            ('if ready { // se',set(),{'seed'}),
            ('if ready { "se',set(),{'seed'}),
        ],20):
            live=prefix+body
            change(version,live)
            got=labels(live,len(live))
            assert include<=got and not exclude&got,(body,got)
        live=prefix+'if ready { if std.sys.Stdio.write_out('
        change(version+1,live)
        assert 'write_out(' in query('signatureHelp',live,len(live))['signatures'][0]['label']
        change(version+2,conditional)
        assert refs(conditional,conditional.index('found'))==sorted(loc(conditional,conditional.index(x),5) for x in ('found.width','found.size'))
        assert file.read_text()==text
        print('Verified unfinished conditions, branch scope, pattern types, navigation and recovery',flush=True)
        send('textDocument/didClose',dict(textDocument=doc))
        assert hints(sample)==[]
        print('Verified inferred types, shadowing, viewport, overlay and close',flush=True)
        send('shutdown',None,9)
        receive(9)
        send('exit',None)
        p.stdin.close()
        p.wait(timeout=4)
    finally:
        if p.poll() is None:p.kill();p.wait()
    assert p.returncode==0 and file.read_text()==text and other.read_text()==peer

    # Start with the unchanged skeleton except for the call in main. The CLI
    # oracle runs in a separate copy so it cannot create the LSP's store.
    import shutil
    root=pathlib.Path(tmp).resolve()/'hello'
    subprocess.run([blood,'new','hello'],cwd=tmp,check=True,stdout=subprocess.DEVNULL)
    file=root/'main.blood'
    doc={'uri':file.as_uri()}
    original=file.read_text()
    unwired=original.replace('write_out(greet())?', 'write_out("Sharif")?')
    assert original!=unwired
    file.write_text(unwired)
    oracle=shutil.copytree(root,root.parent/'oracle')
    check=subprocess.run([blood,'lint'],cwd=oracle,capture_output=True,text=True,timeout=45)
    assert 'unwired_export' in check.stdout+check.stderr and 'hello.greet' in check.stdout+check.stderr,check
    def snapshot():
        return {str(f.relative_to(root)):f.read_bytes() if f.is_file() else None for f in root.rglob('*')}
    expected=snapshot()
    p=subprocess.Popen(command,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    def batch():
        # Order a response after the notifications. Empty diagnostics may be
        # elided when the document did not have a warning to clear.
        send('workspace/symbol',{'query':'greet'},21)
        receive(21)
        notes=published[:]
        published.clear()
        return notes
    def diagnostics(version):
        notes=batch()
        matches=[n['diagnostics'] for n in notes if n['uri']==doc['uri'] and n.get('version')==version]
        assert len(matches)==1,notes
        return matches[0]
    def warning(found,code,source,name):
        items=[x for x in found if x.get('code')==code]
        assert len(items)==1,found
        item=items[0]
        assert item['severity']==2 and item['source']=='blood',item
        idx=source.index(name)
        assert item['range']==dict(start=pos(source,idx),end=pos(source,idx+len(name))),item
    try:
        published.clear()
        send('initialize',dict(rootUri=root.as_uri(),capabilities={'general':{'positionEncodings':[encoding]}}),1)
        receive(1)
        send('initialized',{})
        send('textDocument/didOpen',dict(textDocument={**doc,'text':unwired,'languageId':'blood','version':1}))
        warning(diagnostics(1),'unwired_export',unwired,'greet')
        change(2,original)
        assert diagnostics(2)==[]
        print('CLI and live unwired_export agree. Unsaved production call clears warning.',flush=True)
        def spare(source):
            return source.replace('std.sys.Stdio.write_out', 'let _ = "🌱"; let spare: u64 = 42\n    std.sys.Stdio.write_out')
        unused=spare(original)
        change(3,unused)
        warning(diagnostics(3),'unused_local',unused,'spare')
        change(4,unused.replace('spare','_spare'))
        assert diagnostics(4)==[]
        mixed=unused.replace('"hello from hello\\n"','true',1)
        change(5,mixed)
        found=diagnostics(5)
        assert any(d['code']=='type_mismatch' and d['severity']==1 for d in found),found
        warning(found,'unused_local',mixed,'spare')
        change(6,original)
        assert diagnostics(6)==[]
        print('Live unread binding, Unicode range, ignored name, combined error and clearing verified',flush=True)
        assert snapshot()==expected
        other=root/'peer.blood'
        bridge='namespace hello\npub fn forward() -> str { greet() }\n'
        other.write_text(bridge)
        expected=snapshot()
        through=original.replace('write_out(greet())?', 'write_out(forward())?')
        change(7,through)
        assert not any(n['diagnostics'] for n in batch())
        send('textDocument/didOpen',dict(textDocument={'uri':other.as_uri(),'text':bridge,'languageId':'blood','version':1}))
        assert not any(n['diagnostics'] for n in batch())
        send('textDocument/didChange',dict(textDocument={'uri':other.as_uri(),'version':2},
             contentChanges=[{'text':bridge.replace('greet()', '"Sharif"')}]))
        warning(diagnostics(7),'unwired_export',through,'greet')
        send('textDocument/didClose',dict(textDocument={'uri':other.as_uri()}))
        assert diagnostics(7)==[]
        assert snapshot()==expected
        change(8,spare(unwired))
        both=diagnostics(8)
        warning(both,'unused_local',spare(unwired),'spare')
        warning(both,'unwired_export',spare(unwired),'greet')
        config=root/'blood-lint.json'
        config.write_text(json.dumps({'allow':['unused_local','unwired_export']}))
        change(9,spare(unwired)+'\n')
        assert diagnostics(9)==[]
        config.unlink()
        change(10,unused)
        warning(diagnostics(10),'unused_local',unused,'spare')
        send('textDocument/didClose',dict(textDocument=doc))
        assert any(n['uri']==doc['uri'] and n['diagnostics']==[] for n in batch())
        assert snapshot()==expected
        # A rename arrives as one notification for each open file. They share
        # one check, which must see the unsaved text of both files.
        for who,source in ((file,through),(other,bridge)):
            send('textDocument/didOpen',dict(textDocument={'uri':who.as_uri(),'text':source,'languageId':'blood','version':1}))
        assert not any(n['diagnostics'] for n in batch())
        caller,relay=[source.replace('forward','relay') for source in (through,bridge)]
        send('textDocument/didChange',dict(textDocument={'uri':other.as_uri(),'version':2},
             contentChanges=[{'text':relay}]),flush=False)
        change(2,caller)
        assert refs(caller,caller.index('relay'),True)==sorted([
            loc(caller,caller.index('relay'),5,doc['uri']),loc(relay,relay.index('relay'),5,other.as_uri())])
        notes=batch()
        assert not any(n['diagnostics'] for n in notes),notes
        for who in (file,other):
            send('textDocument/didClose',dict(textDocument={'uri':who.as_uri()}))
        print('Unsaved rename across two open files verified',flush=True)
        excluded=root/'helpers_tests.blood'
        helpers='namespace hello\npub fn only_for_tests() -> u64 { 42 }\ntest "helper" { assert only_for_tests() == 42 }\n'
        excluded.write_text(helpers)
        expected=snapshot()
        send('textDocument/didOpen',dict(textDocument={'uri':excluded.as_uri(),'text':helpers,'languageId':'blood','version':1}))
        send('textDocument/documentSymbol',dict(textDocument={'uri':excluded.as_uri()}),22)
        assert any(d['name']=='only_for_tests' for d in receive(22))
        assert not any(n['diagnostics'] for n in batch() if n['uri']==excluded.as_uri())
        send('shutdown',None,9)
        receive(9)
        send('exit',None)
        p.stdin.close()
        p.wait(timeout=4)
    finally:
        if p.poll() is None:p.kill();p.wait()
    assert p.returncode==0 and snapshot()==expected
    print('Peer reachability, project suppression, close and unchanged workspace verified',flush=True)

    # No successful snapshot before the first request. Later edits to a
    # different open file must invalidate dependants inside a broken buffer.
    root=pathlib.Path(tmp).resolve()/'recovery'
    root.mkdir()
    (root/'package.blood').write_text('Package { name: "demo", entry: "demo.main" }\n')
    file=root/'main.blood'
    doc={'uri':file.as_uri()}
    other=root/'peer.blood'
    peer_doc={'uri':other.as_uri()}
    peer_good='namespace demo\npub fn peer_fn() -> u64 { 0 }\n'
    peer_bad=peer_good.replace(' 0 ',' "bad" ')
    def long_program(front='0',last='peer_fn()',wrong=(),inside=''):
        lines=['namespace demo','pub fn early() -> u64 { '+front+' }']
        for i in range(1,201):
            value='"wrong"' if i in wrong else str(i)
            lines.extend(['']*49)
            lines.append(f'pub fn worker_{i}() -> u64 {{ {value} }}')
        lines.extend(['pub fn late() -> u64 { '+last+' }','pub fn main() -> u64 {',
                      '    let _ = "🍃"; let good = worker_200()',inside,'    good','}'])
        return '\r\n'.join(lines)+'\r\n'
    clean=long_program()
    file.write_bytes(clean.encode())
    other.write_text(peer_good)
    expected=snapshot()
    p=subprocess.Popen(command,cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    latest={}
    def settled():
        notes=batch()
        for note in notes:
            latest[note['uri']]=note['diagnostics']
        return notes
    def errors(who=doc):
        return [(x['code'],x['range']['start']['line']) for x in latest.get(who['uri'],[]) if x['severity']==1]
    def usable(t):
        use=t.rindex('good')
        decl=t.index('good =')
        binding(t,use,decl,'good','let good: u64','Inferred')
        assert refs(t,decl)==[loc(t,use,4,doc['uri'])],refs(t,decl)
        assert 'good' in labels(t,use+2)
        assert (pos(t,decl+4),': u64') in hints(t)
        assert len(query('documentHighlight',t,use))==2
        assert len(request('documentSymbol'))==203
    def peer_change(v,source):
        send('textDocument/didChange',dict(textDocument={**peer_doc,'version':v},contentChanges=[{'text':source}]))
        return settled()
    try:
        published.clear()
        send('initialize',dict(rootUri=root.as_uri(),capabilities={'general':{'positionEncodings':[encoding]}}),1)
        receive(1)
        send('initialized',{})
        bad=[2,97,198]
        type_errors=[('type_mismatch',1+50*i) for i in bad]
        early='let = 0; 0'
        broken=long_program(early,wrong=bad)
        send('textDocument/didOpen',dict(textDocument={**doc,'text':broken,'languageId':'blood','version':1}))
        settled()
        initial=[('syntax_error',1)]+type_errors
        assert errors()==initial,latest
        usable(broken)
        send('textDocument/didOpen',dict(textDocument={**peer_doc,'text':peer_bad,'languageId':'blood','version':1}))
        settled()
        assert errors(peer_doc)==[('type_mismatch',1)] and errors()==initial,latest
        newer=peer_bad+'pub fn other_bad() -> bool { 1 }\n'
        notes=peer_change(2,newer)
        assert errors(peer_doc)==[('type_mismatch',1),('type_mismatch',2)] and errors()==initial,latest
        assert all(n['uri']!=doc['uri'] for n in notes),notes
        peer_change(3,peer_bad.replace('u64','str'))
        assert errors()==initial+[('type_mismatch',10002)] and not errors(peer_doc),latest
        peer_change(4,peer_good)
        assert errors()==initial,latest
        two=long_program(early,'let = 1; 1',bad)
        change(2,two);settled()
        assert errors()==initial+[('syntax_error',10002)],latest
        usable(two)
        missing=long_program('unknown_name',wrong=bad)
        change(3,missing);settled()
        assert errors()==[('unbound_name',1)]+type_errors,latest
        usable(missing)
        brace=broken.replace('{ '+early+' }','{ 0',1)
        change(4,brace);settled()
        assert len(errors())==4 and errors()[1:]==type_errors,latest
        usable(brace)
        same=long_program(inside='    let _a: u64 = "a"; let _b: u64 = "b"')
        change(5,same);settled()
        assert errors()==[('type_mismatch',10005)]*2,latest
        assert latest[doc['uri']][0]['range']!=latest[doc['uri']][1]['range']
        change(6,clean);settled()
        assert not errors() and not errors(peer_doc),latest
        usable(clean)
        # Moving an unchanged diagnostic must invalidate its previous range.
        shifted='// 🍃\r\n'+broken
        change(7,shifted);settled()
        assert errors()==[(code,line+1) for code,line in initial],latest
        usable(shifted)
        # Recovery holes keep a binder available without exposing synthetic
        # typed-hole diagnostics. A user-written hole must still be reported.
        partial=long_program('let tmp = ; let _other: u64 = "oops"; tmp')
        change(8,partial);settled()
        assert errors()==[('syntax_error',1),('type_mismatch',1)],latest
        usable(partial)
        annotated=long_program('let tmp: u64 = missing; let _other: u64 = false; tmp')
        change(9,annotated);settled()
        assert errors()==[('unbound_name',1),('type_mismatch',1)],latest
        lexical=long_program('§',wrong=[2])
        change(10,lexical);settled()
        assert errors()==[('syntax_error',1),type_errors[0]],latest
        usable(lexical)
        blocked=long_program('0','early(1)',wrong=[2]).replace('fn early()', 'fn early(x: )')
        change(11,blocked);settled()
        assert errors()==[('syntax_error',1),type_errors[0]],latest
        genuine=long_program(early,'not_declared()',wrong=[2])
        change(12,genuine);settled()
        assert errors()==[('syntax_error',1),type_errors[0],('unbound_name',10002)],latest
        hole=long_program(early,'$user')
        change(13,hole);settled()
        assert errors()==[('syntax_error',1),('typed_hole',10002)],latest
        change(14,clean);settled()
        assert not errors(),latest
        usable(clean)
        send('textDocument/didClose',dict(textDocument=peer_doc))
        send('textDocument/didClose',dict(textDocument=doc))
        settled()
        send('shutdown',None,9);receive(9);send('exit',None)
        p.stdin.close();p.wait(timeout=4)
    finally:
        if p.poll() is None:p.kill();p.wait()
    assert p.returncode==0 and snapshot()==expected
    print('Verified 203 declarations across 10,000+ lines, cold recovery, peer invalidation, independent errors, navigation and cleanup',flush=True)
