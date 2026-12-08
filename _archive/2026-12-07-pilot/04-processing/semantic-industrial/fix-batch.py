from pathlib import Path
p=Path(__file__).parent
f=p/'batch14a.txt';s=f.read_text(encoding='utf8')
s=s.replace('加拿大首条横贯大陆铁路|Canada’s first transcontinental railway|work','加拿大首条横贯大陆铁路建设|Construction of Canada’s first transcontinental railway|event')
s=s.replace('约翰·阿伦森（John Allanson, 1800—1859年），是木刻家','约翰·阿伦森（John Allanson, 1800—1859年）')
s=s.replace('本章把阿伦森列为木刻家，生卒年为1800至1859年。|The chapter identifies Allanson as a wood engraver, dated 1800–1859.','原书给出阿伦森的生卒年为1800至1859年。|The book gives Allanson’s dates as 1800–1859.')
f.write_text(s,encoding='utf8')
f=p/'batch17a.txt';s=f.read_text(encoding='utf8')
s=s.replace('兰西亚曾在菲亚特公司工作，后来在都灵创办了自己的工厂。|industrial-lancia','文森佐·兰西亚（Vincenzo Lancia, 1881—1937年）|industrial-lancia')
s=s.replace('本章记录兰西亚先从事汽车企业工作，后来在都灵开办工厂。|The chapter describes Lancia working in the motor industry before opening a Turin factory.','原书给出兰西亚的生卒年为1881至1937年。|The book gives Lancia’s dates as 1881–1937.')
f.write_text(s,encoding='utf8')