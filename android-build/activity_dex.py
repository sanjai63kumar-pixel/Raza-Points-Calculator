"""Assemble the small platform-only Android WebView activity."""
import hashlib
import struct
import zlib

def u16(*x):
    return struct.pack('<' + 'H' * len(x), *x)

def u32(*x):
    return struct.pack('<' + 'I' * len(x), *x)

def uleb(value):
    out = bytearray()
    while value >= 128:
        out.append(128 | (value & 127))
        value >>= 7
    out.append(value)
    return bytes(out)

def aligned(n):
    return (n + 3) & ~3

ACT='Landroid/app/Activity;'
CTX='Landroid/content/Context;'
BUNDLE='Landroid/os/Bundle;'
VIEW='Landroid/view/View;'
WEB='Landroid/webkit/WebView;'
SET='Landroid/webkit/WebSettings;'
CHROME='Landroid/webkit/WebChromeClient;'
CLIENT='Landroid/webkit/WebViewClient;'
STR='Ljava/lang/String;'
MAIN='Lapp/razalab/calculator/MainActivity;'
URL='file:///android_asset/index.html'

def method(owner, name, result='V', *args):
    return (owner, name, (result, args))

def invoke(kind, target, *registers):
    return ('invoke',kind,target,registers)

def create_dex():
    init=method(MAIN,'<init>')
    create=method(MAIN,'onCreate','V',BUNDLE)
    back=method(MAIN,'onBackPressed')
    viewfield=(MAIN,'webView',WEB)
    constructor=[invoke('direct',method(ACT,'<init>'),0),('return',)]
    # v3=this, v4=savedInstanceState, v0=WebView, v1=settings/client/URL, v2=boolean.
    on_create=[
        invoke('super', method(ACT,'onCreate','V',BUNDLE),3,4),
        ('new',0,WEB),invoke('direct',method(WEB,'<init>','V',CTX),0,3),
        ('store-view',0,3),
        invoke('virtual',method(WEB,'getSettings',SET),0),('object-result',1),
        ('const4',2,1),
        invoke('virtual',method(SET,'setJavaScriptEnabled','V','Z'),1,2),
        invoke('virtual',method(SET,'setUseWideViewPort','V','Z'),1,2),
        invoke('virtual',method(SET,'setBlockNetworkLoads','V','Z'),1,2),
        ('const4',2,0),
        invoke('virtual',method(SET,'setAllowFileAccess','V','Z'),1,2),
        invoke('virtual',method(SET,'setAllowContentAccess','V','Z'),1,2),
        ('new',1,CHROME),invoke('direct',method(CHROME,'<init>'),1),
        invoke('virtual',method(WEB,'setWebChromeClient','V',CHROME),0,1),
        ('new',1,CLIENT),invoke('direct',method(CLIENT,'<init>'),1),
        invoke('virtual',method(WEB,'setWebViewClient','V',CLIENT),0,1),
        invoke('virtual',method(ACT,'setContentView','V',VIEW),3,0),
        ('string',1,URL),invoke('virtual',method(WEB,'loadUrl','V',STR),0,1),
        ('return',)
    ]
    on_back=[
        ('load-view',0,2),invoke('virtual',method(WEB,'canGoBack','Z'),0),
        ('result',1),('if-zero',1,'finish'),
        invoke('virtual',method(WEB,'goBack'),0),('return',),
        ('label','finish'),invoke('super',method(ACT,'onBackPressed'),2),('return',)
    ]
    defs={init:(1,1,1,0x10001,constructor), create:(5,2,2,0x04,on_create), back:(3,1,1,0x01,on_back)}
    methods=set(defs)
    for _,_,_,_,program in defs.values():
        methods.update(op[2] for op in program if op[0]=='invoke')
    protos={m[2] for m in methods}
    types={m[0] for m in methods}|{MAIN,WEB}
    for result,args in protos:
        types.update((result,*args))
    def shorty(p):
        return ''.join(t[0] if t[0]!='[' else 'L' for t in (p[0],*p[1]))
    strings=sorted(types | {m[1] for m in methods} | {shorty(p) for p in protos} | {URL,viewfield[1]})
    si={s:i for i,s in enumerate(strings)}
    types=sorted(types,key=si.get)
    ti={t:i for i,t in enumerate(types)}
    protos=sorted(protos,key=lambda p:(ti[p[0]],tuple(ti[x] for x in p[1])))
    pi={p:i for i,p in enumerate(protos)}
    methods=sorted(methods,key=lambda m:(ti[m[0]],si[m[1]],pi[m[2]]))
    mi={m:i for i,m in enumerate(methods)}

    string_ids=112
    type_ids=string_ids+4*len(strings)
    proto_ids=type_ids+4*len(types)
    field_ids=proto_ids+12*len(protos)
    method_ids=field_ids+8
    class_defs=method_ids+8*len(methods)
    data_off=class_defs+32
    data=bytearray()
    def pos(): return data_off+len(data)
    def align(): data.extend(bytes(aligned(pos())-pos()))
    sections=[(0,1,0),(1,len(strings),string_ids),(2,len(types),type_ids),
              (3,len(protos),proto_ids),(4,1,field_ids),(5,len(methods),method_ids),(6,1,class_defs)]
    type_lists={}
    for args in dict.fromkeys(p[1] for p in protos if p[1]):
        align()
        type_lists[args]=pos()
        data.extend(u32(len(args))+u16(*(ti[x] for x in args)))
    sections.append((0x1001,len(type_lists),min(type_lists.values())))

    string_offsets=[]
    for s in strings:
        string_offsets.append(pos())
        data.extend(uleb(len(s))+s.encode('ascii')+b'\0')
    sections.append((0x2002,len(strings),string_offsets[0]))

    def encode(program):
        words=[]; labels={}; jumps=[]
        for op,*v in program:
            if op=='invoke':
                kind,target,regs=v
                opcode={'virtual':0x6e,'super':0x6f,'direct':0x70}[kind]
                regbits=sum(r<<(4*i) for i,r in enumerate(regs))
                words.extend((opcode|(len(regs)<<12),mi[target],regbits))
            elif op=='new': words.extend((0x22|(v[0]<<8),ti[v[1]]))
            elif op=='string': words.extend((0x1a|(v[0]<<8),si[v[1]]))
            elif op in ('load-view','store-view'):
                words.extend(((0x54 if op=='load-view' else 0x5b)|(v[0]<<8)|(v[1]<<12),0))
            elif op=='const4': words.append(0x12|(v[0]<<8)|(v[1]<<12))
            elif op in ('result','object-result'): words.append((0x0a if op=='result' else 0x0c)|(v[0]<<8))
            elif op=='return': words.append(0x0e)
            elif op=='if-zero':
                jumps.append((len(words),v[1])); words.extend((0x38|(v[0]<<8),0))
            elif op=='label': labels[v[0]]=len(words)
            else: raise ValueError(op)
        for start,label in jumps: words[start+1]=(labels[label]-start)&65535
        return words
    code_offsets={}
    for fn,(regs,ins,outs,_,prog) in sorted(defs.items(),key=lambda item:mi[item[0]]):
        align()
        code_offsets[fn]=pos(); words=encode(prog)
        data.extend(u16(regs,ins,outs,0)+u32(0,len(words))+u16(*words))
    sections.append((0x2001,len(defs),min(code_offsets.values())))
    class_data=pos()
    # zero static fields, one private instance field, one constructor, two virtual methods
    data.extend(bytes((0,1,1,2))+uleb(0)+uleb(2))
    for category in [[init],sorted((create,back),key=mi.get)]:
        prev=0
        for fn in category:
            data.extend(uleb(mi[fn]-prev)+uleb(defs[fn][3])+uleb(code_offsets[fn]))
            prev=mi[fn]
    sections.append((0x2000,1,class_data))
    align(); map_off=pos(); sections.append((0x1000,1,map_off))
    data.extend(u32(len(sections)))
    for typ,count,off in sorted(sections,key=lambda x:x[2]):
        data.extend(u16(typ,0)+u32(count,off))

    fixed=u32(*string_offsets)+u32(*(si[t] for t in types))
    for p in protos: fixed+=u32(si[shorty(p)],ti[p[0]],type_lists.get(p[1],0))
    fixed+=u16(ti[MAIN],ti[WEB])+u32(si[viewfield[1]])
    for owner,name,p in methods: fixed+=u16(ti[owner],pi[p])+u32(si[name])
    fixed+=u32(ti[MAIN],0x11,ti[ACT],0,0xffffffff,0,class_data,0)
    assert len(fixed)==data_off-112
    header=b'dex\n035\0'+bytes(24)+u32(pos(),112,0x12345678,0,0,map_off,
        len(strings),string_ids,len(types),type_ids,len(protos),proto_ids,
        1,field_ids,len(methods),method_ids,1,class_defs,len(data),data_off)
    out=bytearray(header+fixed+data)
    out[12:32]=hashlib.sha1(out[32:]).digest()
    out[8:12]=u32(zlib.adler32(out[12:]) & 0xffffffff)
    return bytes(out)
