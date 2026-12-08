import csv
from pathlib import Path
items=[
['global-dunand','studied_under','global-sugawara','ch22',32,'瑞士出生的杜南最初学习雕塑，后在巴黎跟随日本漆艺师菅原精造（Sugawara Seizo, 1884—1937）学习漆艺','师承关系有明确原文，当前受控表尚无此谓词。'],
['global-sad','founded_in','1901','ch22',6,'1901年艺术家-装饰家协会（SAD）成立','日期端点归字段，不属于KU-to-KU关系，保留字段证据。'],
['global-rateau','worked_for','global-lanvin','ch22',49,'拉托还设计了朗文时装店的室内，后来担任了这家公司的室内设计部门“朗文装饰工作室”的经理','任职需要机构端点消歧，不能用person→person冒充member_of。'],
['global-air-france','formed_from','五家法国航空公司','ch22',153,'1933年8月，五家法国航空公司联合起来组成法国航空','原文未逐家列出公司名称，保持待决，不造五个机构端点。'],
['global-profit-loss','criticizes','机器生产','ch22',174,'他提出机器摧毁了法国装饰艺术以及西方文化','评价主张以source_claim保留，缺受控批评谓词及宾语消歧。'],
['global-vu','founded_by','吕西安·沃格尔','ch22',202,'1928年，吕西安·沃格尔创办了一本新的新闻周刊 $Vu$ 杂志','期刊创办与作品creator角色有区别，待受控谓词核对。'],
['global-bifur','released_in','1929','ch22',251,'这种字体在1929年发布','日期保留为内容字段，不生成日期知识元凑连边。'],
['global-cassandre','influenced_by','cubism','ch22',217,'对后面这一群设计师而言，立体主义影响更深，特别是以物品碎片形式构成，以及强调用线条表达原本被描绘为体量的事物','影响关系涉及群体范围，需结合整段列举对象审阅，当前不以共现直接放行。']
]
with (Path(__file__).parent/'pending-relations.tsv').open('a',encoding='utf8',newline='') as f:csv.writer(f,delimiter='\t',lineterminator='\n').writerows(items)
