import struct

def pack(fmt,*a):
    return struct.pack('<'+fmt,*a)

def chunk(kind,header,body=b''):
    return pack('HHI',kind,8+len(header),8+len(header)+len(body))+header+body

def pool(strings):
    offsets=[]; data=bytearray()
    for s in strings:
        value=s.encode('utf-16le'); offsets.append(len(data))
        data+=pack('H',len(value)//2)+value+b'\0\0'
    data+=bytes((-len(data))%4)
    return chunk(1,pack('5I',len(strings),0,0,28+4*len(strings),0),
                 b''.join(pack('I',v) for v in offsets)+data)

PACKAGE='app.razalab.calculator'
NONE=0xffffffff
ASN='http://schemas.android.com/apk/res/android'
ICON_PATH='res/drawable-nodpi/launcher.png'
ATTRS={'theme':0x01010000,'label':0x01010001,'icon':0x01010002,'name':0x01010003,
       'exported':0x01010010,'configChanges':0x0101001f,'minSdkVersion':0x0101020c,
       'versionCode':0x0101021b,'versionName':0x0101021c,'targetSdkVersion':0x01010270,
       'allowBackup':0x01010280}

def create_manifest():
    tree=('manifest',[('package',3,PACKAGE),('versionCode',16,1),('versionName',3,'1.0.0')],[
      ('uses-sdk',[('minSdkVersion',16,29),('targetSdkVersion',16,34)],[]),
      ('application',[('theme',1,0x01030241),('label',3,'Raza Points'),('icon',1,0x7f010000),('allowBackup',18,0)],[
        ('activity',[('name',3,PACKAGE+'.MainActivity'),('exported',18,NONE),('configChanges',17,0x4a0)],[
          ('intent-filter',[],[
            ('action',[('name',3,'android.intent.action.MAIN')],[]),
            ('category',[('name',3,'android.intent.category.LAUNCHER')],[])
          ])
        ])
      ])
    ])
    names=list(sorted(ATTRS,key=ATTRS.get))
    def ix(s):
        if s not in names:names.append(s)
        return names.index(s)
    def node(typ,payload):
        return chunk(typ,pack('II',1,NONE),payload)
    ns=pack('II',ix('android'),ix(ASN))
    def element(spec):
        name,attrs,children=spec; i=ix(name); encoded=bytearray()
        for key,typ,v in sorted(attrs,key=lambda a:ATTRS.get(a[0],0)):
            namespace=ix(ASN) if key in ATTRS else NONE
            value=ix(v) if typ==3 else v
            encoded+=pack('IIIHBBI',namespace,ix(key),value if typ==3 else NONE,8,0,typ,value)
        body=node(0x102,pack('II6H',NONE,i,20,20,len(attrs),0,0,0)+encoded)
        for child in children:body+=element(child)
        return body+node(0x103,pack('II',NONE,i))
    xml=node(0x100,ns)+element(tree)+node(0x101,ns)
    rm=chunk(0x180,b'',b''.join(pack('I',ATTRS[k]) for k in sorted(ATTRS,key=ATTRS.get)))
    return chunk(3,b'',pool(names)+rm+xml)

def create_resources():
    typenames=pool(['drawable']);keys=pool(['launcher'])
    package_header_size=288
    package_name=PACKAGE.encode('utf-16le').ljust(256,b'\0')
    header=pack('I',0x7f)+package_name+pack('5I',package_header_size,1,package_header_size+len(typenames),1,0)
    spec=chunk(0x202,pack('BBHI',1,0,0,1),pack('I',0x40000000))
    config=bytearray(64)
    struct.pack_into('<I',config,0,len(config));struct.pack_into('<H',config,14,0xffff)
    type_header_size=20+len(config)
    layout=pack('BBHII',1,0,0,1,type_header_size+4)+config
    entry=pack('HHI',8,2,0)+pack('HBBI',8,0,3,0)
    typ=chunk(0x201,layout,pack('I',0)+entry)
    pkg=chunk(0x200,header,typenames+keys+spec+typ)
    return chunk(2,pack('I',1),pool([ICON_PATH])+pkg)
