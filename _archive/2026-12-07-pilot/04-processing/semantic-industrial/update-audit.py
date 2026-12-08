from pathlib import Path
p=Path(__file__).parent
f=p/'compile-audit.py';s=f.read_text(encoding='utf8')
s=s.replace("ranges={'ch14':[(1,80)],'ch17':[(1,75)],'ch20':[(1,85)]}","ranges={'ch14':[(1,80)],'ch15':[(1,64)],'ch16':[(1,60)],'ch17':[(1,75)],'ch18':[(1,79)],'ch19':[(1,83)],'ch20':[(1,85)],'ch21':[(1,66)]}")
s=s.replace("for line in (p/'relations-input.txt').read_text(encoding='utf8').splitlines():", "for line in ((p/'relations-input.txt').read_text(encoding='utf8')+'\\n'+(p/'relations-next.txt').read_text(encoding='utf8')).splitlines():")
f.write_text(s,encoding='utf8')