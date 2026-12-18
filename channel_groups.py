import re
import unicodedata


# 仅在上游大类已知时用频道名细分，避免把电影里的“足球”等词当成体育分类。
PATTERNS = {
    '新闻': (
        ('财经', r'\b(?:cnbc|bloomberg|fox business|business news|et now|ndtv profit|rbc tv|bnn bloomberg)\b|财经|財經'),
        ('公共事务', r'\b(?:c[ -]?span|parliament|senado|assembleia legislativa|congreso|legislative)\b|议会|議會'),
        ('国际与焦点', r'^(?:bbc news|cgtn|cna international|dw (?:english|arabic|espanol|deutsch)|france 24|al jazeera|africanews|euronews|trt world|tv5monde info)\b'),
    ),
    '体育': (
        ('美式橄榄球', r'\b(?:nfl|hard knocks|american football)\b|美式橄榄球'),
        ('足球', r'\b(?:football|soccer|fifa|uefa|golazo|mutv|real madrid tv|barca tv|inter tv|lazio style channel|solocalcio|mpira tv)\b|足球'),
        ('篮球', r'\b(?:nba|wnba|basketball)\b|篮球|籃球'),
        ('赛车', r'\b(?:formula (?:1|e)|f1|nascar|indycar|motogp|floracing|nhra|racer|rally tv|aci sport|tvs turbo)\b|赛车|賽車'),
        ('格斗', r'\b(?:fight(?:box|ing)?|fite|boxing|combat|mma|ufc|xfc|wrestling|kickboxing)\b|拳击|拳擊|格斗|格鬥'),
        ('球拍运动', r'\b(?:tennis|pickleball|badminton|squash|padel|table tennis)\b|网球|網球|乒乓|羽毛球'),
        ('棒球', r'\b(?:mlb|baseball|softball)\b|棒球'),
        ('冰球与冰雪', r'\b(?:nhl|flohockey|ice hockey|slopes tv|skiing|snowboard)\b|冰球|滑雪'),
        ('高尔夫', r'\b(?:golf|pga tour)\b|高尔夫|高爾夫'),
        ('马术与赛马', r'\b(?:equetv|tjk tv|sky racing|turf movil|horse racing|equestrian|pbr ridepass)\b|马术|馬術|赛马|賽馬'),
        ('其他专项', r'\b(?:volleyball|lacrosse|kabaddi|bowling|cornhole|billiard|cricket|willow sports|poker)\b|排球|板球|台球'),
    ),
    '电影': (
        ('惊悚恐怖', r'\b(?:horror|terror|monsters?\s*&\s*zombies?|frightflix|screamin|watch it scream|thriller|kinomistika)\b|惊悚|驚悚|恐怖'),
        ('悬疑犯罪', r'\b(?:crime|detective|mafia|gangsters|forensic files|kinodetektiv)\b|悬疑|懸疑|犯罪'),
        ('动作冒险', r'\b(?:action|adventure|martial arts|accion|kinoaction|wu tang collection|disaster movies|western[s]?|cine western)\b|动作|動作|冒险|冒險|武侠|武俠'),
        ('科幻奇幻', r'\b(?:sci[- ]?fi|science fiction|fantasy|kinofantastika|outersphere)\b|^dust$|科幻|奇幻'),
        ('喜剧', r'\b(?:comedy|comedie|comedia|kinokomediya)\b|喜剧|喜劇'),
        ('爱情与剧情', r'\b(?:romance|romantico|drama[s]?|kinodrama|russkiy roman|dorama|filmuadrama)\b|爱情|愛情|剧情|劇情'),
        ('家庭与少儿', r'\b(?:family|kids|kidsflix|hallmark movies|pure flix)\b|家庭|少儿|少兒'),
        ('经典电影', r'\b(?:classic|clasico|klassika|kinoklassika|nostalgia|nost|tcm)\b|经典|經典'),
        ('历史与战争', r'\b(?:history movies|war|epics\s*&\s*legends)\b|历史|歷史|战争|戰爭'),
        ('亚洲电影', r'\b(?:korean cinema|kinoasia|asian(?:et)? cinema|asia flix|china\s*&\s*hong kong|k[ .]movies|bhojpuri|bollywood|lollywood|persiana korea)\b|华语电影|華語電影|韩语电影|韓語電影'),
        ('新片', r'\bnew releases\b|新片'),
    ),
    '纪录片': (
        ('自然与动物', r'\b(?:wildlife|animal planet|nat geo wild|nature|wild planet|love nature)\b|动物|動物|自然'),
        ('历史与战争', r'\b(?:history|war|military|ancient)\b|历史|歷史|战争|戰爭|军事|軍事'),
        ('犯罪纪实', r'\b(?:true crime|investigation discovery|forensic files|crime investigation)\b|犯罪纪实|犯罪紀實'),
        ('科学与探索', r'\b(?:science|space|nasa|technology|discovery science|how it.s made)\b|科学|科學|太空'),
    ),
    '少儿': (
        ('学龄前', r'\b(?:cbeebies|nick(?:elodeon)? jr|nickelodeon junior|teletubbies|baby(?:first|tv)|cartoonito|sesame street|disney junior|rai yoyo|looloo kids)\b|早教'),
        ('动画', r'\b(?:cartoon[s]?|kartoon|toon(?:s|cast)?|nicktoons|tom and jerry|smurf[s]?)\b|卡通|动画|動畫'),
    ),
    '音乐': (
        ('古典与爵士', r'\b(?:classical|classic arts showcase|jazz|mezzo|stingray classica|opera)\b|古典|爵士'),
        ('摇滚与金属', r'\b(?:rock(?: tv)?|metal|punk)\b|摇滚|搖滾'),
        ('流行与金曲', r'\b(?:k[ -]?pop|j[ -]?pop|top 40|greatest hits|pop hits|80s|90s|mtv hits)\b|金曲|流行音乐|流行音樂'),
        ('乡村与民谣', r'\b(?:country music|folk music|bluegrass|cmt)\b|乡村音乐|鄉村音樂|民谣|民謠'),
        ('演唱会与现场', r'\b(?:concert[s]?|live music|music live|stingray qello)\b|演唱会|演唱會'),
    ),
}

COMPILED = {genre: tuple((label, re.compile(pattern)) for label, pattern in rules)
            for genre, rules in PATTERNS.items()}

# 按频道所属地分区，不暗示频道节目只报道或服务该地区。
AREAS = {
    '东亚': 'cn hk mo tw jp kr kp mn',
    '东南亚': 'bn id kh la mm my ph sg th tl vn',
    '南亚与中亚': 'af bd bt in kz kg lk mv np pk tj tm uz',
    '西亚': 'ae am az bh cy ge il iq ir jo kw lb om ps qa sa sy tr ye',
    '欧洲': ('ad al at ax ba be bg by ch cz de dk ee es fi fo fr gb gg gi gr hr hu ie im is it je li lt '
             'lu lv mc md me mk mt nl no pl pt ro rs ru se si sj sk sm ua uk va xk'),
    '北美': 'ca us gl bm pm mx',
    '中美与加勒比': 'ag ai aw bb bl bq bs bz cr cu cw dm do gd gp gt hn ht jm kn ky lc mf mq ms ni pa pr sv sx tc tt vc vg vi',
    '南美': 'ar bo br cl co ec fk gf gy pe py sr uy ve',
    '非洲': ('ao bf bi bj bw cd cf cg ci cm cv dj dz eg eh er et ga gh gm gn gq gw ke km lr ls ly ma mg '
             'ml mr mu mw mz na ne ng re rw sc sd sh sl sn so ss st sz td tg tn tz ug yt za zm zw'),
    '大洋洲': 'as au ck fj fm gu ki mh mp nc nf nr nu nz pf pg pn pw sb tk to tv vu wf ws',
}
AREA_BY_CODE = {code: name for name, codes in AREAS.items() for code in codes.split()}
AREA_ORDER = {area: n for n, area in enumerate(AREAS)}
REGION_FALLBACK = {'新闻', '电影', '音乐', '娱乐', '宗教', '综合', '其他'}
SPECIAL_FALLBACK = {'体育': '综合赛事', '少儿': '综合少儿', '纪录片': '综合纪实'}
# 这两个大组的频道密集地区单列，避免一个洲塞进几百个频道。
BUSY_COUNTRIES = {'us': '美国', 'br': '巴西', 'in': '印度', 'gb': '英国', 'uk': '英国',
                  'ru': '俄罗斯', 'mx': '墨西哥', 'ar': '阿根廷', 'cn': '中国内地'}
GEOGRAPHIC_LABELS = set(AREAS) | set(BUSY_COUNTRIES.values()) | {'其他地区'}
LARGE_GROUP = 180


def alphabetical_band(name: str) -> str:
    name = unicodedata.normalize('NFKD', name.upper())
    first = next((char for char in name if char.isalnum()), '')
    for low, high in [('0', '9'), ('A', 'F'), ('G', 'L'), ('M', 'R'), ('S', 'Z')]:
        if low <= first <= high:
            return f'{low}–{high}'
    return '其他名称'


def refined_group(genre: str, name: str, country: str, *, spotlight: bool = False) -> tuple[str, int]:
    normalized = ''.join(c for c in unicodedata.normalize('NFKD', name.casefold()) if not unicodedata.combining(c))
    rules = COMPILED.get(genre, ())
    for index, (label, pattern) in enumerate(rules):
        if pattern.search(normalized):
            return f'{genre}·{label}', index
    if genre == '新闻' and spotlight:
        return '新闻·国际与焦点', 2
    if genre in REGION_FALLBACK:
        area = AREA_BY_CODE.get(country)
        local = BUSY_COUNTRIES.get(country) if genre in {'综合', '其他'} else None
        if local:
            return f'{genre}·{local}', 20
        label = area or '其他地区'
        return f'{genre}·{label}', 30 + AREA_ORDER.get(label, len(AREA_ORDER))
    if genre in SPECIAL_FALLBACK:
        return f'{genre}·{SPECIAL_FALLBACK[genre]}', 99
    return genre, 0
