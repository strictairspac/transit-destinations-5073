PROFILE = {'title': '灯汐接驳·夜班下车地消歧',
 'direction': '按午夜窗口和线路决议生效别名',
 'summary': '夜间接驳值班室根据乘客口述的目的地辨别站台。老简称在两个方向各指一处，下班区间跨过午夜，临时停站必须立即生效。',
 'object': '夜班接驳口语目的地、运行窗口和线路站名词条',
 'outcome': '带时间窗、线路方向和改写证据的下车站指令',
 'workflow': ['接收上车人员问询。', '按当班车路过滤同名简称。', '仍有两处时询问进出方向。', '签发已复核的临时地标别名。', '司机按当前指令播报。']}

RECORDS = [{'id': 'NT-21',
  'name': 'ferry hall',
  'line': 'N1',
  'direction': 'in',
  'start': 1300,
  'end': 90,
  'closed': False,
  'step_free': False},
 {'id': 'NT-22',
  'name': 'border ferry',
  'line': 'N2',
  'direction': 'out',
  'start': 1250,
  'end': 100,
  'closed': False,
  'step_free': True},
 {'id': 'NT-23',
  'name': 'reed gate',
  'line': 'N1',
  'direction': 'in',
  'start': 300,
  'end': 1260,
  'closed': False,
  'step_free': True}]

POLICY = {'aliases': [{'alias': 'dock', 'station': 'NT-21'},
             {'alias': 'dock', 'station': 'NT-22'},
             {'alias': 'hall', 'station': 'NT-21', 'line': 'N1'}],
 'edition': 1}

OTHER_POLICY = {'aliases': [{'alias': 'dock', 'station': 'NT-21'},
             {'alias': 'dock', 'station': 'NT-22'},
             {'alias': 'hall', 'station': 'NT-21', 'line': 'N1'}],
 'edition': 2}

DEMOS = [({'text': 'hall', 'minute': 1380, 'line': 'N1'}, 'NT-21'),
 ({'text': 'dock', 'minute': 1380, 'line': None}, None),
 ({'text': 'border ferry', 'minute': 20, 'line': 'N2'}, 'NT-22')]

COMMANDS = {'publish_alias': '发布复核后的地标别名。', 'close_stop': '停用临时站点。', 'restore_stop': '恢复服务站点。'}
