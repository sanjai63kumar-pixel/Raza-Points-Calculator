from pathlib import Path
import base64, datetime, hashlib, io, mimetypes, os, re, struct, subprocess, zipfile
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID
from activity_dex import create_dex
from app_resources import create_manifest, create_resources, ICON_PATH

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DIST=ROOT/'raza-calculator/dist'
OUT=ROOT/'RazaPoints-1.0.0.apk'

def data_url(name):
    p=DIST/name
    mime={'woff':'font/woff','svg':'image/svg+xml','webp':'image/webp'}[p.suffix[1:]]
    return 'data:'+mime+';base64,'+base64.b64encode(p.read_bytes()).decode()

def offline_page():
    html=(DIST/'index.html').read_text()
    css=(DIST/'styles.css').read_text()
    css=re.sub(r'url\((assets/[^)]+)\)',lambda m:'url('+data_url(m[1])+')',css)
    # Give the original Android 10 WebView alternatives for newer CSS functions.
    css=css.replace('.wrap{width:min(1152px', '.wrap{width:calc(100% - 88px);max-width:1152px;margin-left:auto;margin-right:auto;width:min(1152px',1)
    css=css.replace('font-size:clamp(3rem,','font-size:3.6rem;font-size:clamp(3rem,',1)
    css=css.replace('#score{font:700 clamp(', '#score{font:700 4.5rem/.98 "Barlow Condensed",sans-serif;font:700 clamp(',1)
    scripts=[]
    for module in ['tables','scoring','app']:
        source=(DIST/(module+'.js')).read_text()
        source=re.sub(r'^import [^\n]+\n','',source,flags=re.M)
        source=re.sub(r'^export (?=(?:function|const) )','',source,flags=re.M)
        scripts.append(source)
    script='\n'.join(scripts)
    script=script.replace('select.replaceChildren(...choices.map(value => new Option(value, value)));',
        "select.options.length = 0;\n  for (const value of choices) select.add(new Option(value, value));")
    # Use the WebView's user-initiated clipboard operation on both old and new providers.
    script=script.replace('await navigator.clipboard.writeText(result);',"""const selection = document.createElement('textarea');
    selection.value = result;
    selection.setAttribute('readonly', '');
    selection.style.cssText = 'position:fixed;left:-10000px;top:0';
    document.body.appendChild(selection);
    selection.select();
    selection.setSelectionRange(0, selection.value.length);
    let copied;
    try { copied = document.execCommand('copy'); }
    finally { selection.remove(); byId('copy').focus(); }
    if (!copied) throw new Error('Clipboard unavailable');""")
    html=html.replace('<link rel="stylesheet" href="styles.css">','<style>'+css+'</style>')
    html=html.replace('href="./" class="brand"','href="#senior" class="brand"')
    html=html.replace('assets/raza.svg',data_url('assets/raza.svg'))
    html=html.replace('<script type="module" src="app.js"></script>',"<script>\n'use strict';\n"+script+'\n</script>')
    html=html.replace('<meta name="theme-color"', '''<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:; base-uri 'none'; form-action 'none'"><meta name="theme-color"''')
    return html.encode()

def make_zip(files):
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',allowZip64=False) as archive:
        for name,content,stored in files:
            info=zipfile.ZipInfo(name,(2026,12,10,0,0,0))
            info.compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
            info.create_system=3
            info.external_attr=0o100644<<16
            if stored:
                # Android requires the uncompressed resource table to be 4-byte aligned.
                data_start=buffer.tell()+30+len(name.encode())
                if data_start%4:
                    pad=(-(data_start+6))%4
                    info.extra=struct.pack('<HHH',0xd935,pad+2,4)+bytes(pad)
            archive.writestr(info,content)
    return buffer.getvalue()

def lp(data): return struct.pack('<I',len(data))+data

def sign(zipdata):
    keyfolder=HERE/'private-signing'
    keyfolder.mkdir(exist_ok=True,mode=0o700)
    keyfile=keyfolder/'release.pem'; certfile=keyfolder/'release.der'
    if keyfile.exists():
        key=serialization.load_pem_private_key(keyfile.read_bytes(),password=None)
        cert=x509.load_der_x509_certificate(certfile.read_bytes())
    else:
        key=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        today=datetime.datetime.now(datetime.timezone.utc)
        name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Raza Points Android')])
        cert=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(datetime.datetime(2025,1,1,tzinfo=datetime.timezone.utc))
              .not_valid_after(today+datetime.timedelta(days=365*30)).sign(key,hashes.SHA256()))
        with os.fdopen(os.open(keyfile,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as f:
            f.write(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        certfile.write_bytes(cert.public_bytes(serialization.Encoding.DER))
    eocd=zipdata.rfind(b'PK\x05\x06');cd=struct.unpack_from('<I',zipdata,eocd+16)[0]
    chunks=[]
    for part in (zipdata[:cd],zipdata[cd:eocd],zipdata[eocd:]):
        for i in range(0,len(part),1024*1024):
            piece=part[i:i+1024*1024]
            chunks.append(hashlib.sha256(b'\xa5'+lp(piece)).digest())
    digest=hashlib.sha256(b'\x5a'+struct.pack('<I',len(chunks))+b''.join(chunks)).digest()
    alg=struct.pack('<I',0x0103)
    signed_data=lp(lp(alg+lp(digest)))+lp(lp(cert.public_bytes(serialization.Encoding.DER)))+lp(b'')
    signature=key.sign(signed_data,padding.PKCS1v15(),hashes.SHA256())
    spki=key.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
    signer=lp(signed_data)+lp(lp(alg+lp(signature)))+lp(spki)
    content=struct.pack('<I',0x7109871a)+lp(lp(signer))
    pair=struct.pack('<Q',len(content))+content
    size=struct.pack('<Q',len(pair)+24)
    block=size+pair+size+b'APK Sig Block 42'
    end=bytearray(zipdata[eocd:]);struct.pack_into('<I',end,16,cd+len(block))
    return zipdata[:cd]+block+zipdata[cd:eocd]+end

if __name__=='__main__':
    logo=HERE/'launcher.png'
    subprocess.run(['inkscape',str(DIST/'assets/raza.svg'),'--export-width=192','--export-height=192','--export-filename='+str(logo)],check=True)
    entries=[('AndroidManifest.xml',create_manifest(),False),('classes.dex',create_dex(),False),
             ('resources.arsc',create_resources(),True),(ICON_PATH,logo.read_bytes(),True),
             ('assets/index.html',offline_page(),False)]
    for license_file in sorted((DIST/'assets').glob('*license.txt')):
        entries.append(('assets/licenses/'+license_file.name,license_file.read_bytes(),False))
    OUT.write_bytes(sign(make_zip(entries)))
    print(OUT,OUT.stat().st_size)
