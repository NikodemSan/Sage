from pathlib import Path
import subprocess,zipfile,hashlib,io,json
D=Path(__file__).resolve().parent
record={}
for n in (1601,1602):
    url=f'https://theweekinchess.com/zips/twic{n}g.zip'
    p=D/f'twic{n}g.zip'
    if p.exists():body=p.read_bytes()
    else:
        body=subprocess.check_output(['curl.exe','--fail','--silent','--show-error','--max-time','30','--max-filesize','10000000',url])
        assert 0<len(body)<10000000
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        names=[f for f in z.infolist() if f.filename.lower()==f'twic{n}.pgn']
        assert len(names)==1 and 0<names[0].file_size<100000000
        c=z.read(names[0]).count(b'[Event ')
        assert c>1500
    if not p.exists():
        with p.open('xb') as f:f.write(body)
    record[p.name]=dict(url=url,games=c,size=len(body),sha256=hashlib.sha256(body).hexdigest(),pgn=names[0].filename)
    print(p.name,record[p.name],flush=True)
with (D/'sources.json').open('x',encoding='utf8') as o:json.dump(record,o,indent=2)

