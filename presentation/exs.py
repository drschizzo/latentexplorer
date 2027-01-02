"""Lit un instrument EXS24 de Logic : ses zones (touche, force, découpe) et ses échantillons. Certains sont groupés en un seul fichier, que le lecteur d'Apple n'ouvre pas."""
import struct
def zones(p):
    d=open(p,'rb').read(); big=d[0]==0; E='>' if d[3]==1 or d[:1]==b'\0' else '<'; i=0; Z=[];S=[];G=[]
    while i+84<=len(d):
        sig,size,idn=struct.unpack_from(E+'III',d,i); t=(sig&0x0f000000)>>24; name=d[i+20:i+84].split(b'\0')[0].decode('latin1')
        b=d[i:i+84+size]
        if t==1:
            o=dict(name=name,root=b[85],lo=b[90],hi=b[91],vlo=b[93],vhi=b[94]); o['start'],o['end']=struct.unpack_from(E+'ii',b,96); o['group'],o['sample']=struct.unpack_from(E+'ii',b,172); Z.append(o)
        elif t==2: G.append(name)
        elif t==3: S.append((name,struct.unpack_from(E+'i',b,88)[0]))
        i+=84+size
    return Z,S,G
