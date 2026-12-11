"""Read back the actual package, verifying signing data, manifest, resources and dex links."""
import hashlib,io,struct,subprocess,sys,zlib,zipfile
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding

root=Path(__file__).resolve().parent
apk_path = Path(sys.argv[1]) if len(sys.argv) > 1 else root.parent/'RazaPoints-1.0.0.apk'
apk = apk_path.read_bytes()
def U(buf,o):return struct.unpack_from('<I',buf,o)[0]
def H(buf,o):return struct.unpack_from('<H',buf,o)[0]
def Q(buf,o):return struct.unpack_from('<Q',buf,o)[0]
def fields(buf):
    pos=0;items=[]
    while pos<len(buf):
        n=U(buf,pos);pos+=4;assert pos+n<=len(buf)
        items.append(buf[pos:pos+n]);pos+=n
    assert pos==len(buf);return items

end=apk.rindex(b'PK\x05\x06')
cd=U(apk,end+16);assert apk[cd:cd+4]==b'PK\x01\x02'
assert apk[cd-16:cd]==b'APK Sig Block 42'
start=cd-8-Q(apk,cd-24);assert Q(apk,start)==Q(apk,cd-24)
pair=start+8; assert Q(apk,pair)+pair+8==cd-24 and U(apk,pair+8)==0x7109871a
[signers]=fields(apk[pair+12:cd-24]);[signer]=fields(signers)
sd,sigs,pub=fields(signer);digests,certs,attrs=fields(sd);assert attrs==b''
[cer]=fields(certs);cert=x509.load_der_x509_certificate(cer)
assert cert.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)==pub
[rec]=fields(sigs);[drec]=fields(digests);assert U(rec,0)==U(drec,0)==0x103
[sig]=fields(rec[4:]);cert.public_key().verify(sig,sd,padding.PKCS1v15(),hashes.SHA256())
# Verify the same signature with OpenSSL as a second implementation.
(root/'signed-data.bin').write_bytes(sd);(root/'signature.bin').write_bytes(sig)
(root/'public.pem').write_bytes(cert.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo))
subprocess.run(['openssl','dgst','-sha256','-verify',str(root/'public.pem'),'-signature',str(root/'signature.bin'),str(root/'signed-data.bin')],check=True)
normalized=bytearray(apk[end:]);struct.pack_into('<I',normalized,16,start)
chunks=[]
for s in (apk[:start],apk[cd:end],normalized):
    for offset in range(0,len(s),1<<20):
        x=s[offset:offset+(1<<20)]
        chunks.append(hashlib.sha256(struct.pack('<BI',0xa5,len(x))+x).digest())
[expected]=fields(drec[4:]);assert hashlib.sha256(struct.pack('<BI',0x5a,len(chunks))+b''.join(chunks)).digest()==expected

archive=zipfile.ZipFile(io.BytesIO(apk));assert archive.testzip() is None
for info in archive.infolist():
    if info.compress_type==0:
        dataoff=info.header_offset+30+H(apk,info.header_offset+26)+H(apk,info.header_offset+28)
        assert dataoff%4==0
def children(buf,start):
    pos=start
    while pos<len(buf):
        t,hs,n=struct.unpack_from('<HHI',buf,pos);assert 8<=hs<=n<=len(buf)-pos
        yield t,hs,buf[pos:pos+n];pos+=n
def stringpool(buf):
    assert H(buf,0)==1 and not U(buf,16)&0x100
    out=[]
    for i in range(U(buf,8)):
        ptr=U(buf,20)+U(buf,28+4*i)
        out.append(buf[ptr+2:ptr+2+H(buf,ptr)*2].decode('utf-16le'))
    return out
manifest=archive.read('AndroidManifest.xml');assert U(manifest,4)==len(manifest)
events=[];stack=[]
for t,h,b in children(manifest,8):
    if t==1:
        strings=stringpool(b)
    elif t==0x180:
        ids=list(struct.unpack_from('<'+'I'*((len(b)-8)//4),b,8))
    elif t==0x102:
        n=strings[U(b,20)]; attrs={}
        off=16+H(b,24)
        for i in range(H(b,28)):
            pos=off+H(b,26)*i
            ns,name,raw,size,pad,vt,v=struct.unpack_from('<IIIHBBI',b,pos)
            k=strings[name]; attrs[k]=strings[v] if vt==3 else v
            if ns!=0xffffffff:
                assert strings[ns]=='http://schemas.android.com/apk/res/android' and ids[name]>>24==1
        events.append((tuple(stack+[n]),attrs));stack.append(n)
    elif t==0x103:assert stack.pop()==strings[U(b,20)]
assert not stack
def element(n):return next(attrs for path,attrs in events if path[-1]==n)
assert element('manifest')=={'package':'app.razalab.calculator','versionCode':1,'versionName':'1.0.0'}
assert element('uses-sdk')=={'minSdkVersion':29,'targetSdkVersion':34}
assert element('application')['icon']==0x7f010000
assert element('activity')['exported'] and element('action')['name']=='android.intent.action.MAIN'
assert element('category')['name']=='android.intent.category.LAUNCHER'
assert not any('uses-permission' in p for p,_ in events)
resources=archive.read('resources.arsc')
assert U(resources,8)==1
(gl,_,g),(pk,ps,p)=list(children(resources,12));assert gl==1 and pk==0x200 and ps==288
assert U(p,8)==0x7f and p[12:268].decode('utf-16le').rstrip('\0')==element('manifest')['package']
(ts,_,tt),(ks,_,kk),(spec,_,ss),(typ,hs,tr)=list(children(p,ps))
assert stringpool(tt)==['drawable'] and stringpool(kk)==['launcher'] and typ==0x201 and tr[8]==1
entry=U(tr,16)+U(tr,hs);assert U(tr,entry+4)==0 and tr[entry+11]==3
icon=stringpool(g)[U(tr,entry+12)];assert archive.read(icon).startswith(b'\x89PNG')
dex=archive.read('classes.dex')
assert dex[:8]==b'dex\n035\0' and U(dex,32)==len(dex) and U(dex,36)==112
assert dex[12:32]==hashlib.sha1(dex[32:]).digest() and U(dex,8)==zlib.adler32(dex[12:])&0xffffffff
def variable(offset):
    v=0;shift=0
    while True:
        n=dex[offset];offset+=1;v|=(n&127)<<shift
        if n<128:return v,offset
        shift+=7
def table(offset,stride):
    count=U(dex,offset);start=U(dex,offset+4)
    return [start+i*stride for i in range(count)]
strs=[]
for a in table(56,4):
    count,p=variable(U(dex,a));strs.append(dex[p:p+count].decode())
assert strs==sorted(set(strs))
types=[strs[U(dex,a)] for a in table(64,4)]
proto=[]
for a in table(72,12):
    r=types[U(dex,a+4)];l=U(dex,a+8);args=[]
    if l:args=[types[H(dex,l+4+2*j)] for j in range(U(dex,l))]
    proto.append('('+''.join(args)+')'+r)
methods=[(types[H(dex,a)],strs[U(dex,a+4)],proto[H(dex,a+2)]) for a in table(88,8)]
[cl]=table(96,32);assert types[U(dex,cl)]=='L'+element('activity')['name'].replace('.','/')+';'
assert types[U(dex,cl+8)]=='Landroid/app/Activity;'
p=U(dex,cl+24)
sizes=[]
for i in range(4):v,p=variable(p);sizes.append(v)
assert sizes==[0,1,1,2]
fieldnum,p=variable(p);flags,p=variable(p);assert (fieldnum,flags)==(0,2)
names=[]
for n in sizes[2:]:
    mid=0
    for _ in range(n):
        delta,p=variable(p);mid+=delta;access,p=variable(p);code,p=variable(p)
        name=methods[mid][1];names.append(name)
        regs,ins,outs,tries,dbg,sz=struct.unpack_from('<4H2I',dex,code)
        code+=16;pc=0;calls=[];targets=[];boundaries=set();literals=[]
        while pc<sz:
            boundaries.add(pc);w=H(dex,code+2*pc);op=w&255
            if op in (0x6e,0x6f,0x70):
                m=methods[H(dex,code+2*pc+2)];calls.append(m)
                argc=w>>12;assert argc<=outs
                argregs=H(dex,code+2*pc+4);assert all((argregs>>(4*i)&15)<regs for i in range(argc));k=3
            elif op==0x1a:
                literals.append(strs[H(dex,code+2*pc+2)]);k=2
            elif op in (0x22,0x54,0x5b):k=2
            elif op==0x38:targets.append(pc+H(dex,code+2*pc+2));k=2
            else:assert op in (0x0e,0x0a,0x0c,0x12);k=1
            pc+=k
        assert pc==sz and set(targets)<=boundaries
        if name=='onCreate':
            assert literals==['file:///android_asset/index.html']
            assert calls[-1]==('Landroid/webkit/WebView;','loadUrl','(Ljava/lang/String;)V')
            assert ('Landroid/app/Activity;','setContentView','(Landroid/view/View;)V') in calls
assert set(names)=={'<init>','onCreate','onBackPressed'}
entry=archive.read('assets/index.html')
(root/'page-from-apk.html').write_bytes(entry)
print('Release signature, content digests, alignment, launcher and activity bytecode verified.',len(entry),'bytes of offline page.')
