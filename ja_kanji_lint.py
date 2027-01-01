#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ja_kanji_lint.py — 日本語テキスト内の中国語系漢字(簡体字・繁体字)の検出・修正ツール
=================================================================================

ドキュメントファイル(.md, .txt, .html など)全体と、ソースコードのコメント行を
走査し、誤って使われている中国語系の漢字を検出します。

  - 「修正候補」    : 誤用がほぼ確実な中国語字(例: 关→関, 质→質, 说→説)。--fix で自動修正
  - 「誤字候補」    : 単語レベルの誤変換(例: 後程→後ほど)。--fix-words で適用
  - 「要確認」      : 複数の候補がある字(例: 发→発/髪)や人名に使われうる旧字体。報告のみ
  - 「中華圏専用字」: 日本語に存在しない字(例: 们, 这, 吗)。報告のみ
  - 「重複記号」    : 。。 、、 など。--fix で自動修正
  - 「全角/半角」   : 全角英数・半角カナ。--width で報告・修正

使い方:
  python3 ja_kanji_lint.py <パス...>                  # 検出して報告(既定: 修正しない)
  python3 ja_kanji_lint.py <パス...> --diff           # 修正案を unified diff で表示
  python3 ja_kanji_lint.py <パス...> --fix --backup   # 修正を適用(バックアップ付き)
  python3 ja_kanji_lint.py <パス...> --fix --fix-words --width  # 誤字・表記ゆれも修正
  python3 ja_kanji_lint.py <パス...> --l10n           # 翻訳ファイルの値も走査
  python3 ja_kanji_lint.py --selftest                 # 内部テストを実行

終了コード: 0=検出なし / 1=検出あり / 2=エラー
"""

import argparse
import bisect
import codecs
import contextlib
import difflib
import functools
import io
import itertools
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
import urllib.parse
from collections import namedtuple

# ---------------------------------------------------------------------------
# 1. 文字対応表
# ---------------------------------------------------------------------------

# 誤用がほぼ確実な中国語字(簡体字・繁体字) → 日本語標準(新字体)。--fix で修正する。
# 日本語でも正当に使われる字はここに入れず、_REVIEW_SRC か AMBIGUOUS に置くこと。
_MAP_SRC = """
关:関 门:門 问:問 间:間 闷:悶 闲:閑 闻:聞 闹:鬧 闯:闖 开:開
质:質 图:図 团:団 园:園 圆:円 场:場 块:塊 坚:堅 产:産 严:厳
厅:庁 压:圧 县:県 库:庫 应:応 废:廃 庆:慶 边:辺 达:達 迁:遷
过:過 运:運 进:進 远:遠 违:違 连:連 迟:遅 选:選 递:逓 遗:遺
还:還 录:録 彻:徹 态:態 总:総 忆:憶 恳:懇 恶:悪 悬:懸 战:戦
户:戸 护:護 报:報 拥:擁 择:択 拟:擬 换:換 敌:敵 时:時 显:顕
术:術 东:東 枪:槍 桥:橋 检:検 标:標 树:樹 样:様 查:査 欢:歓
毕:畢 汉:漢 泽:沢 测:測 济:済 润:潤 满:満 渐:漸 灵:霊 烦:煩
热:熱 爱:愛 环:環 现:現 电:電 监:監 码:碼 稳:穏 穷:窮 竞:競
简:簡 类:類 紧:緊 红:紅 约:約 级:級 纪:紀 纯:純 纳:納 纵:縦
纷:紛 纸:紙 纽:紐 线:線 练:練 组:組 细:細 织:織 终:終 绍:紹
经:経 结:結 绘:絵 给:給 络:絡 绝:絶 统:統 继:継 绩:績 维:維
综:綜 绿:緑 缓:緩 编:編 缩:縮 罗:羅 罚:罰 罢:罷 义:義 习:習
联:連 节:節 荣:栄 药:薬 营:営 蓝:藍 虑:慮 补:補 规:規 视:視
觉:覚 览:覧 观:観 计:計 认:認 讨:討 让:譲 训:訓 议:議 讯:訊
记:記 论:論 讲:講 设:設 访:訪 证:証 评:評 识:識 诉:訴 词:詞
译:訳 试:試 诗:詩 话:話 询:詢 该:該 详:詳 语:語 误:誤 说:説
请:請 诸:諸 读:読 课:課 谁:誰 调:調 谈:談 谊:誼 谢:謝 谱:譜
财:財 责:責 败:敗 货:貨 购:購 贴:貼 贵:貴 买:買 费:費 贺:賀
资:資 赏:賞 赔:賠 赠:贈 趋:趨 跃:躍 车:車 轨:軌 转:転 轮:輪
软:軟 轻:軽 载:載 较:較 输:輸 铁:鉄 钱:銭 银:銀 锁:鎖 错:錯
键:鍵 长:長 闭:閉 队:隊 阶:階 阳:陽 阴:陰 际:際 陆:陸 险:険
隐:隠 雾:霧 页:頁 顶:頂 项:項 顺:順 顾:顧 顿:頓 预:預 领:領
题:題 风:風 飞:飛 饮:飲 饱:飽 饭:飯 馆:館 马:馬 驱:駆 验:験
鱼:魚 鸟:鳥 鸡:鶏 龙:龍 龟:亀 两:両 侦:偵 侧:側 俭:倹 债:債
倾:傾 偿:償 兰:蘭 兴:興 养:養 兽:獣 冈:岡 军:軍 农:農 减:減
凤:鳳 凯:凱 击:撃 则:則 刚:剛 创:創 删:刪 剂:剤 剧:劇 劝:勧
务:務 动:動 劳:労 勋:勲 协:協 单:単 卖:売 华:華 卫:衛 变:変
亚:亜 亲:親 亿:億 仓:倉 仪:儀 优:優 伟:偉 启:啓 员:員 响:響
哑:唖 备:備 头:頭 奋:奮 奖:奨 妇:婦 娱:娯 孙:孫 实:実 审:審
宫:宮 宾:賓 对:対 寻:尋 导:導 层:層 岁:歳 岛:島 币:幣 帅:帥
师:師 张:張 弹:弾 强:強 归:帰 扩:拡 扫:掃 扬:揚 执:執 苏:蘇
为:為 书:書 释:釈 沟:溝 洁:潔 狮:獅 猎:猟 暂:暫 笔:筆
骗:騙 驻:駐 骑:騎 鲜:鮮 贰:弐 杂:雑 齐:斉 矿:鉱 疗:療 說:説
稅:税 歲:歳 絕:絶 鄉:郷 內:内 负:負 见:見 贝:貝 专:専 乐:楽
乌:烏 尝:嘗 剑:剣 阅:閲 戶:戸 樱:桜 姬:姫 濑:瀬 绫:綾 萨:薩
绢:絹 绳:縄 聪:聡 蚁:蟻 镇:鎮 鲸:鯨 鹤:鶴 处:処 别:別
"""

# 旧字体や台湾でも使う字など、日本語の人名・固有名詞・専門用語でも使われうる字(報告のみ)。
# 右側は置き換え候補の参考で、--fix では書き換えない。
_REVIEW_SRC = """
坏:壊 泪:涙 粮:糧 凉:涼 變:変 續:続 讀:読 賣:売 繪:絵 淺:浅
滯:滞 鐵:鉄 驛:駅 舍:舎 險:険 實:実 專:専 傳:伝 轉:転 輕:軽
圖:図 團:団 國:国 廢:廃 讓:譲 譯:訳 歸:帰 當:当 發:発 髮:髪
學:学 覺:覚 縣:県 嚴:厳 廳:庁 體:体 假:仮 價:価 兒:児 條:条
藝:芸 舉:挙 與:与 總:総 經:経 繼:継 缺:欠 臟:臓 處:処 從:従
惡:悪 應:応 懷:懐 擔:担 據:拠 擴:拡 擇:択 觸:触 註:注 醫:医
釋:釈 關:関 靜:静 顏:顔 顯:顕 麥:麦 點:点 畫:画 盡:尽 屬:属
峽:峡 恆:恒 勞:労 勵:励 勳:勲 單:単 圍:囲 壓:圧 壯:壮 榮:栄
樂:楽 權:権 歐:欧 沒:没 淨:浄 營:営 獨:独 譽:誉 灣:湾 橫:横
獸:獣 舊:旧 獻:献 隨:随 雜:雑 黨:党 齒:歯 禮:礼 靈:霊 豐:豊
寶:宝 聽:聴 驗:験 檢:検 兩:両 帶:帯 龜:亀 裡:裏 獵:猟
賴:頼 錢:銭 雙:双 濟:済 樓:楼 烟:煙 氣:気 瀨:瀬 筱:篠
遙:遥 适:適 愿:願 惊:驚 晚:晩 极:極 构:構 气:気 泛:汎 确:確
离:離 种:種 网:網 荐:薦 宁:寧 异:異 儿:児 溫:温 緣:縁 歷:歴
醬:醤 雞:鶏 錄:録 价:価 步:歩 戾:戻 壳:殻 广:広 梦:夢 决:決
况:況 盖:蓋 个:個 凭:憑 弃:棄 无:無
"""

# 複数の日本語字に解釈でき、文脈なしでは確定できない文字(報告のみ)
AMBIGUOUS = {
    "发": ["発", "髪"],   # 出发→出発 / 头发→頭髪
    "复": ["復", "複"],   # 恢复→回復 / 复杂→複雑
    "干": ["乾", "幹"],   # 干净→乾浄 / 干部→幹部
    "后": ["後"],         # 然后→然後 (※「后」は日本語でも「皇后」等で使用)
    "并": ["並", "併"],   # 并且→並びに/併せて
    "划": ["画", "劃"],   # 计划→計画
    "冲": ["衝", "沖"],
    "钟": ["鐘", "鍾"],   # 时钟→時鐘 / 人名の钟→鍾
    "历": ["歴", "暦"],   # 历史→歴史 / 日历→日暦
    # 旧字体は人名(例: 西澤, 廣田, 櫻井, 圓谷, 邊)に意図的に使われるため自動修正しない
    "澤": ["沢"],
    "廣": ["広"],
    "櫻": ["桜"],
    "圓": ["円"],
    "邊": ["辺"],
    "涌": ["湧"],         # 「涌」は「湧」の旧字体
    # 現代の日本語として標準的に使われる字(中国語と符号点を共有する)。
    # 自動修正すると日本語側を壊すため報告のみ(候補はあくまで参考)。
    "几": ["幾"],         # 几帳面→きちょうめん
    "机": ["機"],         # 机(つくえ)は常用漢字。中国語の「机」=機とは限らない
    "据": ["拠"],         # 据える/据え置きは常用漢字
    "迹": ["跡"],         # 迹部 など固有名詞に使用
    "于": ["於"],         # 人名用漢字(于保 など)。中国語の前置詞「于」と同形
}

# 日本語で日常的に使う字は単独では報告せず、中国語の語に含まれるときだけ報告する。
_CHINESE_WORDS = {ch: words.split() for ch, words in {
    "机": "手机 飞机 司机 相机 耳机 主机 电机 计算机 打印机 发动机 虚拟机 洗衣机 "
          "录音机 机器 机会 机制 机构 机场 机械 机关 机密 机能 机动 机遇 机票 "
          "机型 机房 机组 机翻 危机 时机 动机 契机 转机 商机 有机 无机 死机 开机 "
          "关机 待机 登机 停机",
    "干": "干净 干活 干嘛 干吗 干什么 干掉 干脆 干扰 干预 干燥 干杯 干部 干事 "
          "干旱 干涉 树干 饼干",
    "据": "数据 根据 依据 证据 据说 据此 据悉 据称 占据 票据 收据 字据 论据 "
          "凭据 单据",
    "几": "几个 几乎 几何 几天 几年 几次 几种 几点 几分 几位 几十 几百 几千 "
          "好几 这几 那几 茶几",
    "于": "关于 对于 由于 属于 基于 等于 位于 至于 用于 终于 处于 在于 大于 "
          "小于 便于 易于 鉴于 于是 过于 敢于 善于 趋于 归于 源于",
    "迹": "痕迹 奇迹 足迹 轨迹 踪迹 笔迹 遗迹 事迹 迹象 血迹 古迹 手迹",
    "涌": "涌现 涌入 涌动 汹涌 喷涌",
    "裡": "這裡 那裡 哪裡 裡面 裡頭",
    "註": "註冊 註明 備註 註銷",
    # 人名に多い旧字体。語の一部が名前と重なりやすいもの(光榮, 廣義, 壯大 など)は載せない
    "澤": "毛澤東 色澤",
    "廣": "廣告 廣播 廣泛 廣場 廣闊 推廣 寬廣 廣東 廣州",
    "櫻": "櫻花 櫻桃",
    "圓": "圓形 圓滿 圓周 圓滑 團圓 圓圈 圓桌 橢圓",
    "邊": "周邊 近邊 旁邊 這邊 那邊 左邊 右邊 身邊 兩邊 一邊 裡邊 外邊 邊緣 邊界 邊框",
    "與": "參與 與其 與此 與會",
    "國": "中國 美國 英國 法國 德國 韓國 泰國 國家 國際 國內 國外 全國 各國 外國",
    "實": "實現 實際 實驗 實在 實施 實用 事實 確實 現實 其實 證實",
    "榮": "榮譽 繁榮 榮耀 虛榮",
    "遙": "遙遠 遙控 遙感 逍遙",
    "淺": "淺顯 深淺 膚淺 淺色",
    "寶": "寶貝 寶藏 寶石 珍寶",
    "豐": "豐富 豐收",
    "條": "條件 條款 條例 這條 那條 線條",
    "團": "團隊 集團 團體 社團",
    "關": "關於 關係 關鍵 相關 有關 關閉 開關 機關",
    "鐵": "鐵路 地鐵 鋼鐵 高鐵",
    "禮": "禮物 禮貌 婚禮 典禮",
    "靜": "安靜 平靜 動靜 冷靜 靜態",
    "兒": "兒童 兒子 女兒 嬰兒 這兒 那兒",
    "龜": "烏龜",
    "賴": "依賴 信賴 賴以",
    "雙": "雙方 雙重 雙手 一雙",
    "繪": "繪製 繪畫 描繪",
    "壯": "強壯 悲壯",
    "勳": "功勳 勳章",
    "恆": "永恆 恆星 恆定",
    "凉": "凉快 凉爽",
    "瀨": "",
    "筱": "",
}.items()}

# 日本語の語に含まれるときは報告しない。「回数据え置き」の「数据」や
# 「若干部分」の「干部」のように、語の境界で中国語の語と重なる誤判定も防ぐ。
_JAPANESE_WORDS = {ch: words.split() for ch, words in {
    "干": "若干 干渉",
    "据": "据え 据わ 据付 据置",
    "几": "几帳 床几",
    "于": "于保",
    "迹": "垂迹 迹部",
    "后": "皇后 太后 王后 后妃 后宮 母后 天后 立后 后土",
    "并": "并河",
    "冲": "冲方",
    "國": "田中國 山中國 竹中國 畑中國 野中國 國分",
    # SUSPICIOUS の字を含む語
    "哪": "哪吒",
    "呀": "嗟呀 呀然",
    "呢": "呢喃",
    "哇": "爪哇",
    "哦": "吟哦",
    "嘛": "喇嘛",
    "咯": "咯血 咯痰",
    "么": "作么生",
}.items()}

# 日本語の常用では使われない中華圏専用の字(報告のみ・自動修正なし)。
# 日本語の語で使う字は、その語を _JAPANESE_WORDS に載せる(喇嘛 など)
SUSPICIOUS = set(
    "们 这 吗 呢 吧 啊 哦 嗯 哇 哪 啦 咯 哟 喽 嘛 呀 咱 咋 啥 甭 "
    "您 你 它 她 懂 妈 爸 很 办 厂 么 呗 嘿".split()
)

# 中国語でよく誤入力される句読点(--punct 指定時のみ修正)
PUNCT = {"，": "、"}

# ---------------------------------------------------------------------------
# 1b. 誤字・脱字・表記ゆれの検出
# ---------------------------------------------------------------------------

# 単語レベルの誤変換辞書。報告は常時、--fix-words 指定時のみ --fix で適用する。
# プロジェクト固有の誤字は --words <JSON>({"誤": "正"} 形式)で追加できる。
# 注意: 助詞の取捨や文脈に依存する言い換えは対象外(誤修正防止のため最小限のみ)。
TYPO_WORDS = {
    "後程": "後ほど",   # 「のちほど」の誤変換
}

# 誤字ではない使い方。「3日後程度」や「その後程なく」の「後」は、前の語の一部
_TYPO_EXCEPTIONS = {
    "後程": re.compile(r"後程(?=度)|(?<=[午今以直最])後程|(?<=[そこあ]の)後程"),
}

# 助詞(かな)の重複。人名・畳語と紛れるため報告のみ。
# ※ はは(母・笑い)/でで(〜でできる)/とと(とともに・こととし)は誤検出が多いため対象外。
# ※ 「ものの」を除外するため、直前が「も」ののの は対象外。
_PARTICLE_DUP_RE = re.compile(r"((?<!も)のの|がが|をを|にに|へへ)")

# 重複句読点は誤入力として自動修正(--fix 時に適用)。
# 3個以上の「。。。」「、、、」は三点リーダー代わりの表現なので対象にしない。
_DUP_PUNCT = [
    (re.compile(r"(?<!。)。。(?!。)"), "。"),
    (re.compile(r"(?<!、)、、(?!、)"), "、"),
    (re.compile(r"(?<!、)、。(?!。)"), "。"),
]

# 半角カナ → 全角カナ(濁点・半濁点は直後の ﾞ/ﾟ と結合)
_HWKANA = {
    "｡": "。", "｢": "「", "｣": "」", "､": "、", "･": "・",
    "ｦ": "ヲ", "ｧ": "ァ", "ｨ": "ィ", "ｩ": "ゥ", "ｪ": "ェ", "ｫ": "ォ",
    "ｬ": "ャ", "ｭ": "ュ", "ｮ": "ョ", "ｯ": "ッ", "ｰ": "ー",
    "ｱ": "ア", "ｲ": "イ", "ｳ": "ウ", "ｴ": "エ", "ｵ": "オ",
    "ｶ": "カ", "ｷ": "キ", "ｸ": "ク", "ｹ": "ケ", "ｺ": "コ",
    "ｻ": "サ", "ｼ": "シ", "ｽ": "ス", "ｾ": "セ", "ｿ": "ソ", "ﾀ": "タ",
    "ﾁ": "チ", "ﾂ": "ツ", "ﾃ": "テ", "ﾄ": "ト",
    "ﾅ": "ナ", "ﾆ": "ニ", "ﾇ": "ヌ", "ﾈ": "ネ", "ﾉ": "ノ",
    "ﾊ": "ハ", "ﾋ": "ヒ", "ﾌ": "フ", "ﾍ": "ヘ", "ﾎ": "ホ",
    "ﾏ": "マ", "ﾐ": "ミ", "ﾑ": "ム", "ﾒ": "メ", "ﾓ": "モ",
    "ﾔ": "ヤ", "ﾕ": "ユ", "ﾖ": "ヨ",
    "ﾗ": "ラ", "ﾘ": "リ", "ﾙ": "ル", "ﾚ": "レ", "ﾛ": "ロ",
    "ﾜ": "ワ", "ﾝ": "ン", "ﾞ": "゛", "ﾟ": "゜",
}
_VOICED = {"ｶ": "ガ", "ｷ": "ギ", "ｸ": "グ", "ｹ": "ゲ", "ｺ": "ゴ",
           "ｻ": "ザ", "ｼ": "ジ", "ｽ": "ズ", "ｾ": "ゼ", "ｿ": "ゾ",
           "ﾁ": "ヂ", "ﾂ": "ヅ", "ﾃ": "デ", "ﾄ": "ド",
           "ﾊ": "バ", "ﾋ": "ビ", "ﾌ": "ブ", "ﾍ": "ベ", "ﾎ": "ボ",
           "ｳ": "ヴ", "ﾜ": "ヷ"}
_HANDAKU = {"ﾊ": "パ", "ﾋ": "ピ", "ﾌ": "プ", "ﾍ": "ペ", "ﾎ": "ポ"}

# ---------------------------------------------------------------------------


def _parse_pairs(source):
    """「誤字:正字」を空白区切りで並べた文字列を [(誤字, 正字)] に変換する。"""
    pairs = []
    for line in source.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        for token in line.split():
            if token.count(":") != 1:
                raise ValueError("対応表の不正なトークン: %r" % token)
            src, dst = token.split(":")
            if len(src) != 1 or len(dst) != 1:
                raise ValueError("対応表のトークンが1文字でない: %r" % token)
            if src == dst:
                raise ValueError("対応表に同一文字ペア(無意味): %r" % token)
            pairs.append((src, dst))
    return pairs


def build_map():
    m = {}
    for src, dst in _parse_pairs(_MAP_SRC):
        if src in m and m[src] != dst:
            raise ValueError("mapping conflict for %r: %r vs %r"
                             % (src, m[src], dst))
        m[src] = dst
    return m


def _encodable(ch, encoding):
    try:
        ch.encode(encoding)
        return True
    except UnicodeEncodeError:
        return False


def _in_japanese_charset(ch):
    """JIS X 0208(cp932)または JIS X 0213 に収録された字か。"""
    return _encodable(ch, "cp932") or _encodable(ch, "euc_jis_2004")


def _in_taiwan_charset(ch):
    """台湾で使われる Big5 系の文字集合に収録された字か。"""
    return _encodable(ch, "big5") or _encodable(ch, "cp950")


MAP = build_map()
for _src, _dst in _parse_pairs(_REVIEW_SRC):
    AMBIGUOUS.setdefault(_src, [_dst])

# scan_text は MAP を先に判定するため、AMBIGUOUS / SUSPICIOUS と同じ文字が
# MAP にも入ると「要確認/専用字」側が黙って無効化される。ロード時に禁止する。
_OVERLAPS = set(MAP) & (set(AMBIGUOUS) | SUSPICIOUS)
if _OVERLAPS:
    raise ValueError("MAP と AMBIGUOUS/SUSPICIOUS の二重登録: %r"
                     % sorted(_OVERLAPS))

# 文脈判定の語は対象の字を含み、その字が文脈で判定する表にあること
for _table, _chars in ((_CHINESE_WORDS, set(AMBIGUOUS)),
                       (_JAPANESE_WORDS, set(AMBIGUOUS) | SUSPICIOUS)):
    for _ch, _words in _table.items():
        if _ch not in _chars or any(_ch not in w for w in _words):
            raise ValueError("文脈判定の語が不正です: %r" % _ch)

# Shift-JIS(cp932)で表せる字と、日本語・台湾の両方の文字集合にある字は、
# 日本語として正当な用法がありうる。自動修正すると本来の表記を壊すため、
# MAP への登録をロード時に禁止する。
_PROTECTED = sorted(c for c in MAP
                    if _encodable(c, "cp932")
                    or (_in_japanese_charset(c) and _in_taiwan_charset(c)))
if _PROTECTED:
    raise ValueError("日本語で使われうる字は _REVIEW_SRC に置くこと: %r"
                     % _PROTECTED)

# ---------------------------------------------------------------------------
# 2. ファイル分類とコメント抽出
# ---------------------------------------------------------------------------

DOC_EXTS = {
    ".md", ".markdown", ".txt", ".rst", ".adoc", ".html", ".htm",
    ".json", ".csv", ".tsv", ".tex", ".srt",
}

# --l10n 指定時に、キーを除いた「値」だけを走査する翻訳ファイル
LOCALE_EXTS = {
    ".po", ".pot", ".strings", ".stringsdict", ".xliff", ".xlf",
    ".properties", ".arb", ".resx", ".ftl", ".yml", ".yaml",
}

# 複数行文字列の区切り → バックスラッシュエスケープの有無
MULTILINE_STRINGS = {
    ".py": {'"""': True, "'''": True},
    ".js": {"`": True}, ".jsx": {"`": True},
    ".ts": {"`": True}, ".tsx": {"`": True}, ".vue": {"`": True},
    ".go": {"`": False},
    ".java": {'"""': True}, ".swift": {'"""': True},
    ".dart": {'"""': True, "'''": True},
    ".kt": {'"""': False}, ".scala": {'"""': False},
    ".cs": {'"""': False},
    ".php": {'"': True, "'": True}, ".rb": {'"': True, "'": True},
    ".graphql": {'"""': True},
    ".toml": {'"""': True, "'''": False},
}

# 正規表現リテラル(/…/)のある拡張子
REGEX_LITERAL_EXTS = {".js", ".jsx", ".ts", ".tsx", ".vue"}

# 行末の「\\」で次の行へ続く文字列のほかに、複数行の文字列を扱わない拡張子
CONTINUED_STRING_EXTS = {".c", ".h", ".cpp", ".cc", ".hpp", ".m"}

# 引用符のない url(//…) を書ける拡張子
CSS_URL_EXTS = {".css", ".scss", ".less", ".vue"}

# 複数行の引用符とヒアドキュメントを mask_shell で取り除く拡張子
SHELL_EXTS = {".sh", ".bash", ".zsh"}

# 式を埋め込める文字列の書き方。式の中には、外側と同じ引用符の文字列も書ける。
#   opens   : 式の開始(長さはそろえる)。最後の字が「(」なら「)」、他は「}」で閉じる
#   quotes  : 式を埋め込める引用符
#   prefix  : 引用符の直前がこれに一致する文字列にだけ埋め込める(None なら常に可)
#   raw     : 引用符の直前がこれに一致すれば「\\」がエスケープにならない。prefix の
#             ない言語では、式も埋め込めない
#   doubled : 式の開始ではなく、ただの字を表す重ね書き。これがある言語では、
#             「\\」を付けても式の開始を打ち消せない
#   format  : 式の後の「:」から先が書式になる
#   ruby    : Ruby の % 記法(%(…) など)と正規表現も文字列として読む
Interpolation = namedtuple("Interpolation",
                           ["opens", "quotes", "prefix", "raw", "doubled",
                            "format", "ruby"],
                           defaults=(None, None, None, False, False))
_JS_TEMPLATE = Interpolation(("${",), "`")
INTERPOLATIONS = {
    # f-string と t-string。同じ引用符を使えるのは 3.12 から
    ".py": Interpolation(("{",), "\"'", re.compile(
        r"(?<!\w)(?:[fFtT][rR]?|[rR][fFtT])$"), None, "{{", True),
    ".js": _JS_TEMPLATE, ".jsx": _JS_TEMPLATE,
    ".ts": _JS_TEMPLATE, ".tsx": _JS_TEMPLATE, ".vue": _JS_TEMPLATE,
    ".kt": Interpolation(("${",), '"'),
    ".swift": Interpolation(("\\(",), '"', raw=re.compile(r"#$")),
    ".dart": Interpolation(("${",), "\"'", raw=re.compile(r"(?<!\w)r$")),
    ".scala": Interpolation(("${",), '"', re.compile(r"(?<!\w)[^\W\d]\w*$"),
                            None, "$$"),
    ".cs": Interpolation(("{",), '"', re.compile(r"\$@?$|@\$$"),
                         re.compile(r"@\$?$"), "{{", True),
    ".rb": Interpolation(("#{",), "\"`", ruby=True),
    ".php": Interpolation(("{$", "${"), '"'),
    ".scss": Interpolation(("#{",), "\"'"),
}

# 言語ごとの、コメント開始と引用符の規則。
#   word_start : 「#」をコメントとみなす直前の字(空白と行頭は常に可)。
#                None なら語の途中でもよい
#   not_before : 直後にこの字が続く「#」は、コメントとみなさない(PHP の属性「#[」、
#                Ruby の式の埋め込み「#{」)
#   raw_quotes : 中の「\\」がエスケープにならない引用符
#   maybe_escaped : raw_quotes の例外として「\\'」を使う方言がある(MySQL など)
#   apostrophe : 「'」の意味。string=文字列の引用符、char=1文字の文字リテラルのときだけ
#                引用符(Rust の 'static や Haskell の x' を除く)、none=引用符ではない
#   word_quotes : 語の直後の引用符は、文字列の開始ではない(don't や 5" など)
#   continued  : 行末が「\\」の行コメントは、次の行へ続く
#   line_end   : 行コメントは、行の途中でもこの記号の前で終わる
#   hash_char  : 「?#」は「#」という字を表す
#   spaced_hash : 「#」は、直後が空白か行末のときだけコメントになる
Syntax = namedtuple("Syntax",
                    ["word_start", "not_before", "raw_quotes", "maybe_escaped",
                     "apostrophe", "word_quotes", "continued", "line_end",
                     "hash_char", "spaced_hash"],
                    defaults=(None, None, "", False, "string", False, False,
                              None, False, False))
DEFAULT_SYNTAX = Syntax()
_C_SYNTAX = Syntax(continued=True)
_SHELL_SYNTAX = Syntax(word_start=";&|()<>`", raw_quotes="'")
SYNTAX = {
    ".sh": _SHELL_SYNTAX, ".bash": _SHELL_SYNTAX, ".zsh": _SHELL_SYNTAX,
    ".yml": Syntax(word_start="", raw_quotes="'", word_quotes=True),
    ".yaml": Syntax(word_start="", raw_quotes="'", word_quotes=True),
    ".toml": Syntax(raw_quotes="'"),
    ".ini": Syntax(word_start="", word_quotes=True),
    ".cfg": Syntax(word_start="", word_quotes=True),
    # nginx は「;」の直後でもよい
    ".conf": Syntax(word_start=";{}", word_quotes=True),
    ".mk": Syntax(word_quotes=True, continued=True),
    ".c": _C_SYNTAX, ".h": _C_SYNTAX, ".cpp": _C_SYNTAX, ".cc": _C_SYNTAX,
    ".hpp": _C_SYNTAX, ".m": _C_SYNTAX,
    ".rs": Syntax(apostrophe="char"), ".hs": Syntax(apostrophe="char"),
    ".el": Syntax(apostrophe="none"), ".clj": Syntax(apostrophe="none"),
    ".lisp": Syntax(apostrophe="none"), ".scm": Syntax(apostrophe="none"),
    ".php": Syntax(not_before="[", line_end="?>"),
    ".rb": Syntax(not_before="{", hash_char=True),
    # MySQL の「# …」。SQL Server の #一時表 や PostgreSQL の「#>」と紛れないものに限る
    ".sql": Syntax(word_start="", raw_quotes="'\"", maybe_escaped=True,
                   spaced_hash=True),
}

# 行単位の引用符の判定では読めない字句。mask_tokens が、コメントを探す前に取り除く。
#   masked : 取り除く字句(文字リテラル、「--」を含む SQL の名前など)
#   kept   : そのまま残すが、中を読み飛ばす字句(ふつうの文字列など)
#   raw    : 終わりの記号が開始の記号で決まる文字列の開始。closer がその終わりを返す
#   skipped: raw と同じ形だが、取り除かずに読み飛ばすもの
#   strings: 「"…"」が行をまたげる言語。中身ごと取り除く
TokenRules = namedtuple("TokenRules",
                        ["masked", "kept", "raw", "closer", "skipped", "strings"],
                        defaults=(None, None, None, None, None, False))
_LINE_STRING = r"\"(?:[^\"\\\n]|\\.)*+\"?"
_C_CHAR = r"'(?:[^'\\\n]|\\.)*+'?"
_C_TOKENS = TokenRules(r"(?<![\w.])\d[\w.]*+(?:'\w++)++",   # 1'000
                       _LINE_STRING + "|" + _C_CHAR)
_CPP_TOKENS = _C_TOKENS._replace(
    raw=r"(?<!\w)(?:u8|[uUL])?R\"[^()\\\s\"]{0,16}\(",
    closer=lambda s: ")" + s[s.index('"') + 1:-1] + '"')
_SCHEME_TOKENS = TokenRules(r"#\\(?:[A-Za-z]+|.)", skipped=r"#\|",
                            closer=lambda s: "|#", strings=True)
TOKEN_RULES = {
    ".c": _C_TOKENS, ".m": _C_TOKENS,
    ".h": _CPP_TOKENS, ".cpp": _CPP_TOKENS, ".cc": _CPP_TOKENS, ".hpp": _CPP_TOKENS,
    ".rs": TokenRules(r"'(?:[^'\\\n]|\\[^\n][^'\\\n]{0,10})'",
                      raw=r"(?<!\w)[bc]?r#*\"",
                      closer=lambda s: '"' + "#" * s.count("#"), strings=True),
    ".swift": TokenRules(kept=_LINE_STRING, raw=r"#+\"(?:\"\")?", skipped=r"\"\"\"",
                         closer=lambda s: s.lstrip("#") + "#" * s.count("#")),
    ".scala": TokenRules(r"'(?=[A-Za-z_])",   # シンボルの 'foo
                         r"'(?:[^'\\\n]|\\[^\n][^'\\\n]{0,8})'|" + _LINE_STRING,
                         skipped=r"\"\"\"", closer=lambda s: s),
    ".lua": TokenRules(kept=_LINE_STRING + "|" + _C_CHAR, raw=r"\[=*\[",
                       closer=lambda s: s.replace("[", "]")),
    # 記号の連なりは、すべて「-」のときだけコメントになる(--> は演算子)
    ".hs": TokenRules(r"(?!-++(?![!#$%&*+./<=>?@\\^|~:\-]))"
                      r"[!#$%&*+./<=>?@\\^|~:\-]++",
                      r"\w[\w']*+|'(?:[^'\\\n]|\\[^\n][^'\\\n]{0,10})'|"
                      + _LINE_STRING),
    ".sql": TokenRules(r"`[^`\n]*`|\[[^\[\]'\"\n]*\]",
                       r"'[^'\n]*'|\"[^\"\n]*\""),
    ".mk": TokenRules(r"\\[\\#]"),
    ".erl": TokenRules(r"\$(?:\\.|.)|'(?:[^'\\\n]|\\.)*+'", strings=True),
    ".clj": TokenRules(r"\\(?:[a-z]+|.)", strings=True),
    ".el": TokenRules(r"(?<![^\s()\[\]'`,])\?(?:\\.|[^\\])", r"\\.", strings=True),
    ".lisp": _SCHEME_TOKENS, ".scm": _SCHEME_TOKENS,
}

# 同じ形式として扱う拡張子(--ext や --all で文書として読むもの)
SAME_FORMAT = {
    ".markdown": ".md", ".mdx": ".md", ".mdown": ".md", ".mkd": ".md",
    ".mkdn": ".md", ".qmd": ".md", ".rmd": ".md", ".mdc": ".md",
    ".jsonc": ".json", ".json5": ".json", ".geojson": ".json",
    ".webmanifest": ".json", ".code-workspace": ".json",
    ".htm": ".html", ".xhtml": ".html", ".asciidoc": ".adoc", ".asc": ".adoc",
    ".rest": ".rst", ".latex": ".tex", ".ltx": ".tex",
}

# --all 指定時でも走査しない(バイナリと分かっている)拡張子
BINARY_EXTS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".webp", ".heic",
    ".tif", ".tiff", ".pdf", ".zip", ".gz", ".tgz", ".bz2", ".xz", ".7z",
    ".rar", ".tar", ".jar", ".war", ".class", ".so", ".dylib", ".a", ".o",
    ".obj", ".exe", ".dll", ".bin", ".pyc", ".pyo", ".woff", ".woff2",
    ".ttf", ".otf", ".eot", ".mp3", ".m4a", ".wav", ".ogg", ".flac",
    ".mp4", ".mov", ".avi", ".mkv", ".webm", ".psd", ".ai", ".sketch",
    ".xls", ".xlsx", ".doc", ".docx", ".ppt", ".pptx", ".icns", ".sqlite",
    ".db", ".dmg", ".iso", ".wasm", ".xlsm",
}

# ブロックコメントの定義。nested は入れ子可、line_start は行頭でのみ有効な記号。
BlockComment = namedtuple("BlockComment",
                          ["open", "close", "nested", "line_start"],
                          defaults=(False, False))

# 入れ子にできる /* */。SQL は方言により異なり、入れ子にできない方言で数えると
# 後続のコードまでコメントとみなすため、通常の /* */ として扱う
_NESTED_C_COMMENT = BlockComment("/*", "*/", nested=True)

# 拡張子 → (行コメントマーカー群, ブロックコメント(1つ or 複数) or None)
# 3つ目の要素は、行頭(字下げの直後)でのみ有効な行コメントマーカー群。
# INI の「;」は、nginx.conf のように文の区切りにも使われるため行頭に限定する。
EXT_LANG = {
    ".py": (["#"], None),
    ".rb": (["#"], BlockComment("=begin", "=end", line_start=True)),
    ".sh": (["#"], None), ".bash": (["#"], None), ".zsh": (["#"], None),
    ".yml": (["#"], None), ".yaml": (["#"], None), ".toml": (["#"], None),
    ".ini": (["#"], None, [";"]), ".cfg": (["#"], None, [";"]),
    ".conf": (["#"], None, [";"]),
    ".r": (["#"], None), ".mk": (["#"], None),
    ".js": (["//"], ("/*", "*/")), ".jsx": (["//"], ("/*", "*/")),
    ".ts": (["//"], ("/*", "*/")), ".tsx": (["//"], ("/*", "*/")),
    ".go": (["//"], ("/*", "*/")), ".c": (["//"], ("/*", "*/")),
    ".h": (["//"], ("/*", "*/")), ".cpp": (["//"], ("/*", "*/")),
    ".cc": (["//"], ("/*", "*/")), ".hpp": (["//"], ("/*", "*/")),
    ".java": (["//"], ("/*", "*/")), ".kt": (["//"], _NESTED_C_COMMENT),
    ".swift": (["//"], _NESTED_C_COMMENT), ".rs": (["//"], _NESTED_C_COMMENT),
    ".php": (["//", "#"], ("/*", "*/")), ".dart": (["//"], _NESTED_C_COMMENT),
    ".cs": (["//"], ("/*", "*/")), ".scala": (["//"], _NESTED_C_COMMENT),
    ".m": (["//"], ("/*", "*/")), ".vue": (["//"], (("/*", "*/"), ("<!--", "-->"))),
    ".scss": (["//"], ("/*", "*/")), ".less": (["//"], ("/*", "*/")),
    ".proto": (["//"], ("/*", "*/")), ".graphql": (["#"], None),
    ".css": ([], ("/*", "*/")),
    ".sql": (["--", "#"], ("/*", "*/")),
    ".lua": (["--"], (("--[[", "]]"), ("--[=[", "]=]"), ("--[==[", "]==]"))),
    ".hs": (["--"], BlockComment("{-", "-}", nested=True)),
    ".clj": ([";"], None), ".el": ([";"], None), ".lisp": ([";"], None),
    ".scm": ([";"], None),
    ".erl": (["%"], None), ".tex": (["%"], None),
}

# 拡張子のないファイル名 → 同じ規則で扱う拡張子
BASENAME_EXT = {"Makefile": ".mk", "makefile": ".mk", "Rakefile": ".rb",
                "Gemfile": ".rb", "Vagrantfile": ".rb"}

DEFAULT_EXCLUDES = [
    ".git", ".svn", ".hg", "node_modules", "__pycache__", ".venv", "venv",
    ".tox", "dist", "build", "target", "vendor", ".idea", ".vscode",
    ".next", "coverage", ".build", "Pods", ".terraform", "__MACOSX",
]

DEFAULT_MAX_SIZE_MB = 10  # --max-size の既定値

# --backup が作成するファイルの接尾辞。元の内容を保持するため走査・修正しない
BACKUP_SUFFIX = ".bak-ja-kanji-lint"

# 意図的に中国語で書かれたファイルと推定できるファイル名パターン
# (README_zh.md, README.zh-CN.md, messages_zh_CN.properties など)
ZH_NAME_RE = re.compile(r"(?:^|[_\-.])(zh(?:[-_](?:cn|tw|hans|hant))?|cn)(?:[_\-.]|$)",
                        re.IGNORECASE)

# --l10n 時に中国語ロケールと判定する、利用者が指定したパスのディレクトリ名(zh-Hans.lproj, zh_CN など)。
# 「cn」単独はプロジェクト名などと紛れるため、ディレクトリ名では判定しない。
ZH_DIR_RE = re.compile(r"(?:^|[_\-.])zh(?:[-_](?:cn|tw|hk|sg|hans|hant|r[a-z]{2}))?"
                       r"(?:[_\-.]|$)", re.IGNORECASE)
# --l10n がないときと、「.」などの指定でパスに現れない親ディレクトリ用。
# 「zh-tools」のようなプロジェクト名を除き、ロケール名だけのものに限る。
ZH_LOCALE_RE = re.compile(r"zh(?:[-_](?:hans|hant))?(?:[-_](?:cn|tw|hk|sg|mo))?"
                          r"(?:\.lproj)?", re.IGNORECASE)

# ファイル自身による、訳文の言語の宣言
_ZH_TAG = r"zh(?:[-_][A-Za-z0-9_\-]*)?"
_ZH_TAG_RE = re.compile(_ZH_TAG, re.I)
_PO_ZH_RE = re.compile(r'(?:"|\\n)Language:\s*%s\s*(?:\\n|")' % _ZH_TAG, re.I)
_PO_ENTRY_RE = re.compile(r"^msgid\b", re.M)
_ARB_ZH_RE = re.compile(r'"@@locale"\s*:\s*"%s"' % _ZH_TAG, re.I)
_YAML_ZH_RE = re.compile(r"([\"']?)%s\1\s*:(?=\s|$)" % _ZH_TAG, re.I)
# タグ1つ。コメントと、中身がタグではない要素は1つとして読む
_XML_TAG_RE = re.compile(
    r"<!--.*?(?:-->|\Z)|<(script|style)\b.*?(?:</\1\s*>|\Z)"
    r"|<(/?)([A-Za-z][\w:.-]*)((?:[^<>\"']++|\"[^\"]*\"|'[^']*')*+)>", re.I | re.DOTALL)
_LANG_ATTR_RE = re.compile(r"\s(?:xml:)?lang\s*=\s*[\"']?([\w-]+)", re.I)
_XLIFF_LANG_RE = re.compile(r"\s(?:target-language|trgLang)\s*=\s*[\"']([^\"']*)", re.I)
_HTML_VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
                   "link", "meta", "source", "track", "wbr"}
# 終了タグを省ける要素と、それを終わらせる開始タグ
_HTML_OPTIONAL_END = {
    name: set(closers.split()) for names, closers in (
        ("p", "address article aside blockquote center details div dl fieldset"
              " figcaption figure footer form h1 h2 h3 h4 h5 h6 header hgroup hr"
              " main menu nav ol p pre search section table ul"),
        ("li", "li"), ("dt dd", "dt dd"), ("rt rp", "rt rp"),
        ("option", "option optgroup"), ("optgroup", "optgroup"),
        ("td th", "td th tr tbody thead tfoot"), ("tr", "tr tbody thead tfoot"),
        ("tbody thead tfoot", "tbody thead tfoot"))
    for name in names.split()}
_HTML_CLOSING_TAGS = set().union(*_HTML_OPTIONAL_END.values())
# 中の開始タグが、外側の要素を終わらせない要素
_HTML_SCOPE_TAGS = {"ul", "ol", "menu", "dl", "table", "select", "datalist", "button",
                    "object", "template"}
_HTML_SCOPE_MAX = 100   # 終わらせる要素を探す深さ
# JSON と YAML のフロー形式の、文字列(と直後の「:」)か記号
_FLOW_TOKEN_RE = re.compile(
    r"(\"(?:[^\"\\]|\\.)*(?:\"|\\?\Z)|'[^']*(?:'|\Z)|[^\s\[\]{},:\"'][^\s\[\]{},:]*)(\s*:)?"
    r"|[\[\]{},]", re.DOTALL)

# --fix で書き換えない領域(検出結果としては報告する)
# 長い英数字列で計算量が行長の2乗にならないよう、語の先頭でのみ照合を始める
_URL_START_RE = re.compile(r"(?<![A-Za-z0-9+.\-])[A-Za-z0-9+.\-]+://")
# 後ろに続く本文を含めないよう、全角の記号や表の区切りで終わる(かなは _url_spans)
_URL_REST = (r"[^\s<>\"'`)\]|\u3001-\u3003\u3008-\u3011\u3014-\u301f"
             r"\uff01-\uff0f\uff1a-\uff20\uff3b-\uff40\uff5b-\uff65%s]*")
_URL_REST_RE = re.compile(_URL_REST % "")
_CSV_URL_REST_RE = re.compile(_URL_REST % ",")
_CSV_QUOTED_RE = re.compile(r"\"(?:[^\"]|\"\")*\"")
_URL_QUOTED_RE = re.compile(r"[^\s<>\"']*")
_URL_CLOSERS = {'"': '"', "'": "'", "<": ">"}
_URL_HOST_RE = re.compile(r"[^/?#]*")
_URL_IDN_RE = re.compile(r".*\.[A-Za-z]+(?::\d+)?")
_URL_KANA_RE = re.compile(r"[\u3041-\u30ff\uff66-\uff9f]")
# シェルのヒアドキュメント。終端の語は引用符や「\\」を含んでよい(<<\\EOF など)
_SHELL_HEREDOC_RE = re.compile(r"<<(-?)[ \t]*((?:'[^']*'|\"[^\"]*\"|\\."
                               r"|[^\s;&|()<>'\"\\`])+)")
_SHELL_WORD_QUOTES_RE = re.compile(r"'([^']*)'|\"([^\"]*)\"|\\(.)")
_RUBY_HEREDOC_RE = re.compile(r"(?<![<\w)\]])<<([~-]?)([\"'`]?)([^\W\d]\w*)\2")
_PHP_HEREDOC_RE = re.compile(r"<<<[ \t]*(['\"]?)([^\W\d]\w*)\1[ \t]*$")
_LEADING_WORD_RE = re.compile(r"\s*([^\W\d]\w*)")
_LUA_COMMENT_RE = re.compile(r"--\[(=*)\[")
_CSS_URL_RE = re.compile(r"\burl\(\s*[^\s()\"']+\s*\)", re.IGNORECASE)
# PHP のタグがないファイルを HTML(Blade など)と判定する行
_PHP_TEMPLATE_RE = re.compile(r"^[ \t]*(?:</?[A-Za-z!]|@[A-Za-z]|\{\{|\{!!)", re.M)
# PHP のコードの開始と、コードの中で「?>」を探すときに読み飛ばすもの
_PHP_OPEN_RE = re.compile(r"<\?(?!xml\b)(?:php\b|=)?", re.IGNORECASE)
_PHP_TOKEN_RE = re.compile(
    r"'[^'\\]*(?:\\.[^'\\]*)*(?:'|\\?\Z)|\"[^\"\\]*(?:\\.[^\"\\]*)*(?:\"|\\?\Z)"
    r"|/\*.*?(?:\*/|\Z)|(?://|#(?!\[))(?:(?!\?>)[^\n])*|\?>", re.DOTALL)
_NOT_NEWLINE_RE = re.compile(r"[^\n]")
# 引用やリストの記号に続くフェンスも認識する
_MD_FENCE_RE = re.compile(r"((?:[ \t]*(?:>|[-*+](?=[ \t])|\d{1,9}[.)](?=[ \t])))*"
                          r"[ \t]*)(`{3,}|~{3,})(.*)$")
_MD_QUOTE_RE = re.compile(r"[ \t]*>")
# 段落が終わり、新しいブロックが始まる行(引用・リスト・見出し・表)
_MD_BLOCK_RE = re.compile(r"[ \t]*(?:[>|]|[-*+][ \t]|\d{1,9}[.)][ \t]|#{1,6}(?:[ \t]|$))")
_MD_HEADING_RE = re.compile(r"[ \t]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)*#{1,6}[ \t]+(.*)")
_MD_QUOTES_RE = re.compile(r"(?:[ \t]*>)*")
_MD_HEADING_ID_RE = re.compile(r"[ \t]*\{:?[ \t]*#([^\s{}]+)[^{}]*\}[ \t]*$")
_MD_WIKI_LINK_RE = re.compile(r"\[\[(?!#)([^\[\]|]+)")
_MD_UNDERLINE_RE = re.compile(r" {0,3}(?:=+|-+)[ \t]*")
_MD_ANCHOR_RE = re.compile(r"[<\\\"']*#")
_MD_LINK_TEXT_RE = re.compile(r"\[([^\[\]]*)\]\([^()]*\)")
_HTML_CODE_RE = re.compile(r"<(script|style)\b[^<>]*>(.*?)(?:</\1|\Z)", re.I | re.DOTALL)
# 閉じているときに限り保護する、コードの要素
_HTML_PRE_RE = re.compile(r"<(pre|code|samp|kbd)(?:\s[^<>]*)?>", re.I)
# Markdown では、行頭で始まり閉じているものだけ(本文で名前に触れただけのものを除く)
_MD_HTML_CODE_RE = re.compile(r"^ {0,3}<(script|style)\b[^<>]*>", re.I | re.M)
_MD_BACKTICKS_RE = re.compile(r"`+")
# リンク先は <…> で囲めば空白を、囲まなければ対になった括弧を含んでよい
_MD_LINK_RE = re.compile(r"\]\([ \t]*(<[^<>]*>|(?:[^()\s]|\([^()\s]*\)?)+)")
# 参照定義 [ラベル]: リンク先 "題名"(脚注の [^1]: は本文なので除く)
_MD_REFDEF_RE = re.compile(r"(?:[ \t]*>)*[ \t]*\[(?!\^)[^\]]+\]:[ \t]*"
                           r"(<[^<>]*>|\S+)(?=[ \t]*$|[ \t]+[\"'(])")
# リンク先のほか、CSS・スクリプト・ページ内リンクから参照される属性
_HTML_ATTR_NAMES = (
    r"href|src|srcset|poster|action|formaction|cite|id|name|class|for|form"
    r"|list|headers|usemap|aria-(?:labelledby|describedby|controls|owns|details"
    r"|flowto|activedescendant)")
# ほかの文脈でも使う語なので、タグの中に限って保護する属性
_HTML_TAG_ATTR_NAMES = (
    r"style|data|target|formtarget|background|longdesc|manifest|ping|slot|part"
    r"|itemprop|itemref|itemid|itemtype|property|popovertarget|commandfor|value"
    r"|data-[\w.:-]+|on[a-z]+")
_HTML_ATTR_RE = re.compile(
    r"\b(?:%s)\s*=\s*(\\?\"[^\"]*\"|\\?'[^']*')" % _HTML_ATTR_NAMES, re.IGNORECASE)
# タグの中に限り、引用符のない値と、スクリプトが比べる value や data-* なども保護する
_HTML_TAG_RE = re.compile(r"<[A-Za-z](?:[^<>\"']++|\"[^\"]*\"|'[^']*')*+")
_HTML_TAG_ATTR_RE = re.compile(
    r"\"[^\"]*\"|'[^']*'|(?<=[\s\"'])(?:%s|%s)\s*=\s*"
    r"(\\?\"[^\"]*\"|\\?'[^']*'|[^\s\"'=<>`\\]+)"
    % (_HTML_ATTR_NAMES, _HTML_TAG_ATTR_NAMES), re.IGNORECASE)
# reStructuredText・AsciiDoc・TeX の、ファイルや URL を指す部分
_FILE_REF_RES = {
    ".rst": re.compile(
        r"^\s*\.\.\s+(?:\|[^|]*\|\s*)?(?:image|figure|include|literalinclude)::\s*(\S.*)"
        r"|^\s*\.\.\s+_[^:]+:\s+(\S.*)|^\s*:(?:file|target):\s*(\S.*)"
        r"|:(?:doc|download):`(?:[^`<]*<)?([^`<>]+)|`[^`<]*<([^`<>]+)>`_"),
    ".adoc": re.compile(
        # 画像などのファイル名は空白を含んでよい
        r"^\s*(?:image|video|audio|include)::([^\s\[\]][^\[\]]*)\["
        r"|(?<!\w)image:([^\s:\[\]](?:(?!image:)[^\[\]])*+)\["
        # ほかの文書を指す <<a.adoc#b,題名>>
        r"|<<(?=[^<>,]*+[,>])([^<>,#]+(?:\.a(?:scii)?doc|#)[^<>,]*)|"
        # 空白や括弧で区切った「…[」ごとに1回だけ照合する
        r"(?<![^\s\[\]])(?=[^\s\[\]]++\[)"
        r"(?:(?!\b(?:link|image|include|video|audio|xref):)[^\s\[\]])*+"
        r"(?:xref:([^\s\[\]]*[.#][^\s\[\]]*)|(?!xref)\w+::?([^\s\[\]]+))\["),
    ".tex": re.compile(
        r"\\(?:includegraphics|includepdf|includeonly|input|include|subfile"
        r"|bibliography(?:style)?|addbibresource|bibitem|url|href|lstinputlisting"
        r"|verbatiminput|graphicspath|(?:[Nn]o|[Pp]aren|[Ff]oot|[Ff]ootfull|[Ff]ull"
        r"|[Tt]ext|[Aa]uto|[Ss]mart|[Ss]uper)?[Cc]ite[A-Za-z]*)\*?"
        r"(?:[ \t]*\[[^\[\]]*\])*+[ \t]*\{([^{}]*+(?:\{[^{}]*+\}[^{}]*+)*+)\}"),
}
# 文書の中のコード。文書全体をつないだ文字列に対して照合する
_DOC_CODE_RES = {
    ".rst": re.compile(r"``((?:[^`\n]++|\n(?![ \t]*(?:\n|\Z))|`(?!`))++)``"
                       r"|:(?:code|samp|file|command):`([^`\n]+)`"),
    # "`…`" と '`…`' は引用符であり、コードではない
    ".adoc": re.compile(r"(?<![\"'])`([^`\n]+)`"),
    ".tex": re.compile(r"\\(?:verb|lstinline(?:\[[^\[\]\n]*\])?)\*?"
                       r"(?:([^\w\s*{\[])([^\n]*?)\1|\{([^{}\n]*)\})"
                       r"|\\mintinline(?:\[[^\[\]\n]*\])?\{[^{}\n]*\}\{([^{}\n]*)\}"),
}
_TEX_VERBATIM_RE = re.compile(r"\\begin\{(verbatim\*?|[BL]?Verbatim\*?|lstlisting|minted"
                              r"|alltt|comment|filecontents\*?)\}")
_RST_CODE_RE = re.compile(r"(\s*)(?:\.\.\s+(?:code-block|code|sourcecode|parsed-literal"
                          r"|highlight|raw|math|graphviz|digraph|mermaid|doctest"
                          r"|testcode|testoutput)::.*|(?!\s*\.\.(?:\s|$)).*::\s*)")
_RST_OPTION_RE = re.compile(r"\s*:[\w-]+:")
_ADOC_BLOCK_RE = re.compile(r"(-{4,}|\.{4,}|\+{4,}|`{3,})(?<!`)[ \t]*|(`{3,})[\w,+-]*[ \t]*")
_ADOC_SOURCE_RE = re.compile(r"\[(?:source|listing|literal)\b[^\]]*\][ \t]*|\[,[^\]]*\][ \t]*")
# Markdown の、次の行にあるリンク先
_MD_TARGET = r"(<[^<>\n]*>|(?:[^()\s]|\([^()\s]*\)?)+)"
_MD_NEXT_LINE_LINK_RE = re.compile(
    r"\]\([ \t]*\n[ \t]*%s|^[ \t]*\[(?!\^)[^\]\n]+\]:[ \t]*\n[ \t]*(<[^<>\n]*>|\S+)"
    r"(?=[ \t]*$|[ \t]+[\"'(])" % _MD_TARGET, re.M)
# Jekyll と Hugo の、ファイルを指すタグ
_MD_SHORTCODE_RE = re.compile(
    r"\{%-?[ \t]*(?:link|post_url)[ \t]+([^%]*)"
    r"|\{%-?[ \t]*include(?:_relative|_cached)?[ \t]+([^\s%]+)"
    r"|\{\{[<%][ \t]*(?:rel)?ref[ \t]+([^<>%]*)")
# フロントマターの、ページやファイルを指す項目
_MD_FRONT_RE = re.compile(r"[\w\"'-][^:=]*[:=]|#|\s*$")
_MD_FRONT_KEY_RE = re.compile(
    r"\s*(?:-\s+)?[\"']?(?:slug|permalink|url|id|alias|aliases|redirect_from|redirect_to"
    r"|image|cover|thumbnail|layout|path|src|file|bibliography|css|translationKey)[\"']?"
    r"\s*[:=]", re.I)
_RST_TOCTREE_RE = re.compile(r"(\s*)\.\.\s+toctree::")
# JSON の値のうち、ファイルや要素を指すもの(#/defs/…, ./img/…, 図.png など)
_JSON_PATH_RE = re.compile(r"(?:#|\.{1,2})?/[^\s、。]*|[a-z0-9_.@~-]+/[^\s、。]*"
                           r"|[^\s、。]*\.[A-Za-z][A-Za-z0-9]{0,4}")
# 文字列を1つずつ読み飛ばし、直後に区切りがあればキーとみなす。閉じない文字列は
# 行末まで1回で読む(エスケープされた引用符から照合をやり直すと2乗時間になる)
_QUOTED = r"\"(?:[^\"\\]|\\.)*(?:\"|\\?$)"
_JSON_STRING_RE = re.compile(r"(%s)(\s*:)?" % _QUOTED)
_STRINGS_TOKEN_RE = re.compile(r"(?:%s|[\w.\-]+)(\s*=)?" % _QUOTED)
# JS の正規表現リテラルと、その直前に来うる字・語。除算や JSX のタグと紛れるため、
# 「/」の直後が空白や「>」のものは対象にしない
_JS_REGEX_RE = re.compile(r"/(?![*/>\s])(?:[^\\/\[]|\\.|\[(?:[^\]\\]|\\.)*\])+"
                          r"/[A-Za-z]*")
_JS_REGEX_BEFORE_RE = re.compile(
    r"(?:^|[(,=:\[!&|?;{+*%~^-]|=>|(?<![\w$.])(?:return|typeof|case|in|of|delete|void"
    r"|throw|new|else|do|instanceof|yield|await))$")
_JS_REGEX_MAX = 1000   # 照合する最大の長さ(長い行で2乗時間にしない)
# Ruby の % 記法。種類の字を省けるのは、剰余と紛れない記号のときに限る
_RUBY_PERCENT_RE = re.compile(r"%([qQwWiIrsx](?=[^\w\s])|(?=[(\[{<|!/]))(.)")
# Ruby の % 記法と正規表現の直前に来うる字・語。値の後なら剰余か除算、「:/」は
# シンボル、「?/」は文字。「puts %(…)」のような、名前と空白の後も文字列とみなす
_RUBY_LITERAL_BEFORE_RE = re.compile(
    r"(?:^|[(,=\[!&|;{+*~^<>-])\s*$|[:?]\s+$"
    r"|(?<![\w$@:.])(?:if|elsif|unless|while|until|when|case|in|and|or|not|return"
    r"|then|else|do)\s+$"
    r"|(?<![\w$@:])([^\W\d]\w*[?!]?)\s+$")
_CHAR_LITERAL_RE = re.compile(r"'(?:[^'\\]|\\.[^'\\]{0,10})'")
_QUOTE_CHAR_RE = re.compile(r"[\"'\\]")
_RUBY_TERNARY_RE = re.compile(r"[\w)\]}\"'?!]\s+\?$")
_RUBY_CHAR_BEFORE_RE = re.compile(r"\$$|(?:^|[^\w)\]}])\?$")
# バックスラッシュで引用符をエスケープする SQL 方言の書き方('it\\'s' など)
_SQL_ESCAPE_RE = re.compile(r"\\['\"]\w")

# 翻訳ファイルのキー部分
_XLIFF_TARGET = r"(?:[\w.\-]+:)?target"   # 名前空間の接頭辞が付いてもよい
_L10N_TAGS = {".xliff": _XLIFF_TARGET, ".xlf": _XLIFF_TARGET, ".resx": "value",
              ".stringsdict": "string"}
# .resx の、文字列ではない値(ファイルへの参照や画像)を持つ要素
_RESX_DATA_RE = re.compile(r"<((?:meta)?data)\b[^<>]*\s(?:mime)?type\s*=\s*[\"']"
                           r"(?!System\.String\b)[^<>]*>")
_STRINGS_KEY_RE = re.compile(r"\s*(?:\"(?:[^\"\\]|\\.)*\"|[\w.\-]+)\s*=\s*")
# .strings のコメントか文字列。値なら1つ目のグループに「=」が入る
_STRINGS_ITEM_RE = re.compile(r"/\*.*?(?:\*/|\Z)|//[^\n]*"
                              r"|(=\s*)?(\"[^\"\\]*(?:\\.[^\"\\]*)*(?:(\")|\\?\Z))", re.DOTALL)
# YAML のフロー形式({…} […])の要素。順に、引用符で始まる要素とキーの「:」、
# 区切り、空白、それ以外の要素(途中に引用符を含んでよい)
_YAML_FLOW_RE = re.compile(r"(%s|'[^']*(?:'|$))(\s*:)?|([,\[\]{}])|\s+"
                           r"|[^,\[\]{}\"'\s][^,\[\]{}]*" % _QUOTED)
_YAML_FLOW_START_RE = re.compile(r"\s*(?:-\s+)*(?=[{\[])")
_YAML_PLAIN_KEY_RE = re.compile(r"(?:\?\s+)?([^\s:][^:]*(?::(?=\S)[^:]*)*):(?=\s|$)")
# 翻訳ファイルのプレースホルダー(--fix で書き換えない)
_BRACE_RE = re.compile(r"[{}]")
_SIMPLE_PLACEHOLDER_RE = re.compile(r"\{[^{}\"]*\}")
# %(name)s、.stringsdict の %#@name@、Symfony の %name%(「50%」の後は除く)
_PERCENT_PLACEHOLDER_RE = re.compile(r"%\([^()\s]*\)|%(?:\d+\$)?#@[^@\s]*@"
                                     r"|(?<![\d%])%\w+%")
# Fluent の $name、{ name }、{ -name }、選択肢の [name]
_FTL_PLACEHOLDER_RE = re.compile(r"\$[\w\-]+|\{\s*-?[\w.\-]+|^\s*\*?\[[^\]\n]*\]",
                                 re.MULTILINE)
# XLIFF のタグ。<ph> などの中身は、訳文ではなく元の書式のコード
_XLIFF_TAG_RE = re.compile(r"<(?:((?:[\w.\-]+:)?(?:ph|bpt|ept|it))\b[^<>]*(?<!/)>[^<>]*</\1"
                           r"|[^<>!][^<>]*)>")
_QUOTED_VALUE_RE = re.compile(_QUOTED + r"|'[^']*'")
# .properties のキーと区切り。区切りは「=」「:」のほか、空白だけでもよい
_PROPERTIES_KEY_RE = re.compile(r"[ \t\f]*(?:[^\\=: \t\f]|\\.)*"
                                r"([ \t\f]*[=:]?[ \t\f]*)")
_FTL_KEY_RE = re.compile(r"-?[\w-]+\s*=\s*")
_FTL_ATTR_RE = re.compile(r"\s*\.[\w-]+\s*=\s*")
# 素のキーは最初の「:」までを一度に読む(空白の連続で計算量が2乗にならない形)
# 後ろが空白でない「:」と、前が空白でない「#」はキーの一部
_YAML_KEY_RE = re.compile(r"\s*(?:-\s+)*+(?:(?:\"(?:[^\"\\]|\\.)*\"|'[^']*')\s*"
                          r"|(?:[^\s#:'\"]|:(?=[^\s:]))[^:#]*"
                          r"(?:(?::(?=\S)|(?<!\s)#)[^:#]*)*):(?=\s|$)")
# 行頭の「-」「?」「:」「---」と、値の前のタグやアンカー
_YAML_MARKS_RE = re.compile(r"(?:---\s+)?\s*(?:[-?:]\s+)*")
_YAML_EXPLICIT_KEY_RE = re.compile(r"\s*(?:-\s+)*+\?(?=\s|$)")
_YAML_PROPS_RE = re.compile(r"\s*(?:[&!]\S*\s+)*")
# ブロックスカラーの開始(「|」や「>2-」)。グループは字下げの指定
_YAML_BLOCK_RE = re.compile(r"[|>][-+]?([1-9])?[-+]?(?:\s+#.*|\s*)")
# フロー形式を1つずつ読む。順に、コメント、開く括弧、閉じる括弧、引用符。語の途中の
# 引用符や「#」は、語の一部として読む
_YAML_FLOW_STEP_RE = re.compile(r"((?:^|\s+)#.*)|\s+|([\[{])|([\]}])|([\"'])|[,:]"
                                r"|[^\s,:\[\]{}\"'][^\s,\[\]{}]*")
_YAML_MAX_RETRIES = 20
_YAML_DOCUMENT_RE = re.compile(r"(?:---|\.\.\.)(?:\s|$)")
# 引用符の中身。閉じれば1つ目のグループに引用符が入る
_YAML_QUOTE_RES = {'"': re.compile(r"(?:[^\"\\]|\\.|\\$)*(\")?"),
                   "'": re.compile(r"(?:[^']|'')*(?:(')(?!'))?")}

# かな。中国語でも使う「・」を除き、半角カナを含む
_KANA_RE = re.compile(r"[\u3041-\u309f\u30a1-\u30fa\u30fc-\u30ff\uff66-\uff9d]")
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f]")
# 行の分割(改行文字を保持する)。\r\n / \n / \r だけを行の区切りとする
_LINE_RE = re.compile(r"[^\r\n]*(?:\r\n|\n|\r)|[^\r\n]+")
_RAW_LINE_RE = re.compile(_LINE_RE.pattern.encode("ascii"))


class SkipFile(Exception):
    """対象外としてスキップすべきファイル。"""


class BinaryFile(IOError):
    """NUL を含むなど、テキストではないと判定したファイル。"""


def _char_literal_end(line, i, syntax):
    """文字列の引用符ではない「'」(line[i])の、次に読む位置を返す。"""
    m = (_CHAR_LITERAL_RE.match(line, i) if syntax.apostrophe == "char"
         else None)
    return m.end() if m else i + 1


def _is_word_quote(line, i, syntax):
    """line[i] の引用符が、don't のように語の直後にあり、文字列を開かないものか。"""
    return syntax.word_quotes and i > 0 and line[i - 1].isalnum()


def _quotes_unbalanced(line, syntax=DEFAULT_SYNTAX):
    """行頭から引用符の対応をたどると、閉じないまま行末に達するか。

    個数の偶奇では判定しない。"can't" のように、正しく閉じた文字列の中に
    アポストロフィがあるだけの行を、対応が崩れた行と誤認するため。
    """
    q = None
    skip = 0   # ここより前は読み飛ばす
    for m in _QUOTE_CHAR_RE.finditer(line):
        i, c = m.start(), m.group()
        if i < skip:
            continue
        if c == "\\":
            if q and q not in syntax.raw_quotes:
                skip = i + 2
        elif q is None:
            if c == "'" and syntax.apostrophe != "string":
                skip = _char_literal_end(line, i, syntax)
            elif not _is_word_quote(line, i, syntax):
                q = c
        elif c == q:
            q = None
    return q is not None


def _is_comment_start(line, i, marker, syntax=DEFAULT_SYNTAX):
    """line[i] にある marker がコメントの開始になりうるか(引用符は考慮しない)。

    line は文字列でも、字のリストでもよい。
    """
    prev = line[i - 1] if i > 0 else None
    if marker == "//":
        # 「https://...」のスキーム部分をコメント開始と誤認しない
        return prev != ":"
    if marker == "#":
        # シェルの $# や ${x#…}、YAML の「C#」のような語の途中の # を除く
        if (syntax.word_start is not None and prev is not None
                and not prev.isspace() and prev not in syntax.word_start):
            return False
        if (syntax.not_before and i + 1 < len(line)
                and line[i + 1] == syntax.not_before):
            return False
        if (syntax.spaced_hash and i + 1 < len(line)
                and not line[i + 1].isspace()):
            return False
        if (syntax.hash_char and prev == "?"
                and not (i > 1 and re.match(r"[\w)\]}]", line[i - 2]))):
            return False
    return True


def _find_marker_quoted(line, marker, start, limit=None, syntax=DEFAULT_SYNTAX):
    """文字列リテラル(引用符)の外側にある marker を limit より前で探す。"""
    q = None
    i = start
    n = len(line) if limit is None else limit
    while i < n:
        c = line[i]
        if q:
            if c == "\\" and q not in syntax.raw_quotes:
                i += 2
                continue
            if c == q:
                q = None
            i += 1
            continue
        if c == "'" and syntax.apostrophe != "string":
            i = _char_literal_end(line, i, syntax)
            continue
        if c in ('"', "'"):
            if not _is_word_quote(line, i, syntax):
                q = c
            i += 1
            continue
        if line.startswith(marker, i):
            if _is_comment_start(line, i, marker, syntax):
                return i
            i += len(marker)
            continue
        i += 1
    return -1


def _find_marker_plain(line, marker, start, limit=None, syntax=DEFAULT_SYNTAX):
    """引用符を考慮せず marker を探す(_is_comment_start の規則のみ適用)。"""
    n = len(line) if limit is None else limit
    i = line.find(marker, start)
    while i != -1 and i < n:
        if _is_comment_start(line, i, marker, syntax):
            return i
        i = line.find(marker, i + len(marker))
    return -1


def find_marker(line, marker, start, limit=None, unbalanced=None,
                syntax=DEFAULT_SYNTAX):
    """marker の位置を返す。無ければ -1。

    引用符を考慮した検索で見つからない場合、引用符が閉じないまま行末に達する行
    (例: 文字列の外の it's のようなアポストロフィで判定が崩れている行)
    ならば単純検索にフォールバックし、コメント検出の取りこぼしを防ぐ。
    """
    j = _find_marker_quoted(line, marker, start, limit, syntax)
    if j == -1:
        if unbalanced is None:
            unbalanced = _quotes_unbalanced(line, syntax)
        if unbalanced:
            j = _find_marker_plain(line, marker, start, limit, syntax)
    return j


def _next_plain(line, marker, pos, cache):
    """pos 以降の marker の位置を返す。結果を再利用し、長い行でも線形に保つ。"""
    cached = cache.get(marker, -2)
    if cached == -1 or cached >= pos:
        return cached
    cached = line.find(marker, pos)
    cache[marker] = cached
    return cached


def _block_comments(block):
    """EXT_LANG のブロックコメント指定を BlockComment のタプルにそろえる。"""
    if not block:
        return ()
    if isinstance(block, BlockComment):
        return (block,)
    if isinstance(block[0], str):
        return (BlockComment(*block),)
    return tuple(b if isinstance(b, BlockComment) else BlockComment(*b)
                 for b in block)


def _matches_line_start(line, marker):
    """行頭の marker か(=begin のように後ろが空白か行末のものに限る)。"""
    return (line.startswith(marker)
            and (len(line) == len(marker) or line[len(marker)].isspace()))


def _find_block_open(line, blocks, start, cache, unbalanced, syntax):
    """start 以降で最初のブロックコメント開始の (位置, BlockComment) を返す。"""
    candidates = []
    for b in blocks:
        if b.line_start:
            if start == 0 and _matches_line_start(line, b.open):
                return 0, b
            continue
        p = _next_plain(line, b.open, start, cache)
        if p != -1:
            candidates.append((p, b))
    best, opened = -1, None
    for p, b in sorted(candidates, key=lambda c: c[0]):
        if best != -1 and p >= best:
            break
        j = find_marker(line, b.open, start, best if best != -1 else None,
                        unbalanced, syntax)
        if j != -1 and (best == -1 or j < best):
            best, opened = j, b
    return best, opened


@functools.lru_cache(maxsize=None)
def _nesting_re(block):
    return re.compile("(%s)|%s" % (re.escape(block.open),
                                   re.escape(block.close)))


def _find_block_end(line, start, block, depth):
    """ブロックコメントの終了直後の位置と深さを返す。行内で閉じなければ -1。"""
    if block.line_start:
        if _matches_line_start(line, block.close):
            return len(line), 0
        return -1, depth
    if not block.nested:
        e = line.find(block.close, start)
        return (e + len(block.close), 0) if e != -1 else (-1, depth)
    for m in _nesting_re(block).finditer(line, start):
        depth += 1 if m.group(1) else -1
        if depth == 0:
            return m.end(), 0
    return -1, depth


def _check_nesting(bodies, row, pos, opened, blocks):
    """入れ子にできるコメントを開いたとき、(opened, blocks) を必要なら補正する。

    row 行の pos は開始記号の直後。文字列の中の「/*」などを開始と誤認すると、
    以降の正しいコメントも入れ子に数え、ファイルの残りをすべてコメントとみなして
    しまう。最後まで閉じないときは、以降は入れ子を数えず最初の終了記号で閉じる。
    """
    if not opened.nested:
        return opened, blocks
    e, depth = _find_block_end(bodies[row], pos, opened, 1)
    while e == -1 and row + 1 < len(bodies):
        row += 1
        e, depth = _find_block_end(bodies[row], 0, opened, depth)
    if e != -1:
        return opened, blocks
    return (opened._replace(nested=False),
            [b._replace(nested=False) for b in blocks])


def _line_syntax(line, syntax):
    """行内の書き方に合わせて引用符の規則を補正する。"""
    if syntax.maybe_escaped and _SQL_ESCAPE_RE.search(line):
        return syntax._replace(raw_quotes="")
    return syntax


def _is_continued(line):
    """行が「\\」で終わり、次の行へ続くか(「\\\\」は「\\」という字)。"""
    return (len(line) - len(line.rstrip("\\"))) % 2 == 1


def iter_comment_spans(bodies, lang, syntax=DEFAULT_SYNTAX):
    """各行(改行除去済み)ごとのコメント領域 (行index, start, end) を列挙する。"""
    line_markers, block = lang[0], lang[1]
    start_markers = tuple(lang[2]) if len(lang) > 2 else ()
    blocks = _block_comments(block)
    active = None
    depth = 0
    carried = False   # 前の行の行コメントが続いている
    for i, line in enumerate(bodies):
        n = len(line)
        if n == 0:
            carried = False
            continue
        if carried:
            yield i, 0, n
            carried = _is_continued(line)
            continue
        if start_markers and not active:
            indent = n - len(line.lstrip())
            if line.startswith(start_markers, indent):
                yield i, indent, n
                continue
        spans = []
        pos = 0
        if active:
            e, depth = _find_block_end(line, 0, active, depth)
            if e == -1:
                spans.append((0, n))
                pos = n
            else:
                spans.append((0, e))
                pos = e
                active = None
        cache = {}
        rules = _line_syntax(line, syntax)
        unbalanced = _quotes_unbalanced(line, rules)
        while pos < n:
            bs, opened = _find_block_open(line, blocks, pos, cache, unbalanced,
                                          rules)
            # 行コメントは次のブロック開始より前にある場合だけ意味を持つ
            lm = None
            for m in line_markers:
                bound = bs if bs != -1 else None
                if lm is not None and (bound is None or lm < bound):
                    bound = lm
                p = _next_plain(line, m, pos, cache)
                if p == -1 or (bound is not None and p >= bound):
                    continue
                j = find_marker(line, m, pos, bound, unbalanced, rules)
                if j != -1:
                    lm = j
            if lm is None and bs == -1:
                break
            # Lua の --[[ は行コメント -- と同じ位置で始まるためブロックを優先する
            if bs != -1 and (lm is None or bs <= lm):
                opened, blocks = _check_nesting(
                    bodies, i, bs + len(opened.open), opened, blocks)
                e, depth = _find_block_end(line, bs + len(opened.open),
                                           opened, 1)
                if e == -1:
                    spans.append((bs, n))
                    active = opened
                    break
                spans.append((bs, e))
                pos = e
            else:
                stop = line.find(syntax.line_end, lm) if syntax.line_end else -1
                if stop != -1:
                    spans.append((lm, stop))
                    pos = stop + len(syntax.line_end)
                    unbalanced = False   # コメントの中の引用符は数えない
                    continue
                spans.append((lm, n))
                carried = syntax.continued and _is_continued(line)
                break
        for s, e in spans:
            yield i, s, e


def _js_regex_end(line, i):
    """line[i] の「/」が正規表現リテラルの開始なら、その直後の位置を返す。"""
    before = line[max(0, i - 32):i].rstrip()
    if not _JS_REGEX_BEFORE_RE.search(before):
        return -1
    m = _JS_REGEX_RE.match(line, i, min(len(line), i + _JS_REGEX_MAX))
    return m.end() if m else -1


# 読んでいる文字列や式。
#   kind      : f=式を埋め込める文字列, s=ほかの文字列, {=式, :=書式, (=式の中の括弧
#   closer    : 終わりの記号
#   escape    : 次の字と合わせて読み飛ばす記号(なければ None)
#   nest      : 中で対になっていれば数える括弧(Ruby の %(…) など)
#   width     : 開始の記号の長さ
#   multiline : 行をまたげる
#   masked    : 式がなくても、行単位の判定では読めないため取り除く
_Text = namedtuple("_Text", ["kind", "closer", "escape", "nest", "width",
                             "multiline", "masked"],
                   defaults=(None, None, 1, True, False))


def _is_ruby_char(line, i):
    """line[i] の引用符が、Ruby の特殊変数($' など)か文字リテラル(?" など)か。"""
    if (line[i] not in "\"'`"
            or not _RUBY_CHAR_BEFORE_RE.search(line[max(0, i - 2):i])):
        return False
    # 値の後の「x ?'a':'b'」は、文字リテラルではなく三項演算子
    return not (_RUBY_TERNARY_RE.search(line[max(0, i - 32):i])
                and re.match(r"[^%s]{0,200}%s\s*:" % (line[i], line[i]),
                             line[i + 1:i + 220]))


def _ruby_literal_at(line, i):
    """line[i] で始まる Ruby の % 記法か正規表現を _Text で返す。なければ None。"""
    m = _RUBY_PERCENT_RE.match(line, i) if line[i] == "%" else None
    if line[i] == "%" and not m:
        return None
    before = _RUBY_LITERAL_BEFORE_RE.search(line[max(0, i - 32):i])
    if not before:
        return None
    if not m:
        # 名前の後の「/」は、直後が空白なら除算
        if before.group(1) and line[i + 1:i + 2].isspace():
            return None
        # 「total /size」は除算のこともあるため、同じ行で閉じるときに限る
        return _Text("f", "/", "\\", multiline=not before.group(1), masked=True)
    kind, opener = m.groups()
    pair = "([{<".find(opener)
    return _Text("s" if kind and kind in "qwis" else "f",
                 ")]}>"[pair] if pair != -1 else opener, "\\",
                 opener if pair != -1 else None, m.end() - i, True, True)


def _string_at(line, i, delims, rule, syntax):
    """line[i] で始まる文字列を _Text で返す。文字列の開始でなければ None。"""
    if rule.ruby and line[i] in "%/":
        return _ruby_literal_at(line, i)
    if rule.ruby and _is_ruby_char(line, i):
        return None
    if line[i] not in "\"'" and line[i] not in rule.quotes:
        return None
    delim = next((d for d in delims if line.startswith(d, i)), line[i])
    before = line[max(0, i - 32):i]
    raw = rule.raw.search(before) if rule.raw else None
    if rule.prefix:
        embeds = rule.prefix.search(before) is not None
    else:
        embeds = raw is None and delim[0] in rule.quotes
    escape = "\\"
    verbatim = raw is not None and "@" in raw.group()
    if verbatim:   # C# の @"…"。「""」が引用符を表し、行をまたげる
        delim, escape = '"', '""'
    elif raw or not delims.get(delim, delim not in syntax.raw_quotes):
        escape = None
    return _Text("f" if embeds else "s", delim, escape, None, len(delim),
                 delim in delims or verbatim,
                 verbatim or (embeds and rule.prefix is not None))


def _interpolated_end(bodies, row, i, delims, rule, lang, syntax,
                      regex_literals=False):
    """式を埋め込める文字列の終わりを探す。

    bodies[row][i] はその開始の記号。"${d["key"]}" のように式の中で同じ引用符を
    使えるため、入れ子を数える。戻り値は (閉じたか, 行, 桁, 式があるか,
    式の中のコメントの (行, 開始, 終了))。閉じたときの位置は文字列の直後、
    閉じないときは読むのをやめた所を指す。複数行にできない文字列は、式の途中で
    だけ行をまたげる。
    """
    line_markers, blocks = lang[0], _block_comments(lang[1])
    # 式の中はコードと分かっているので、「#{」も文法どおりコメントとして読む
    code_syntax = syntax._replace(not_before=None)
    comments = []
    stack = [_string_at(bodies[row], i, delims, rule, syntax)]
    found = stack[0].masked
    i += stack[0].width
    while True:
        line = bodies[row]
        n = len(line)
        while i < n:
            c = line[i]
            kind, closer, escape, nest = stack[-1][:4]
            if kind in "fs":
                if kind == "f" and rule.doubled and line.startswith(
                        rule.doubled, i):
                    i += len(rule.doubled)
                elif kind == "f" and line.startswith(rule.opens, i):
                    i += len(rule.opens[0])
                    stack.append(_Text("{", ")" if line[i - 1] == "(" else "}"))
                    found = True
                elif escape and line.startswith(escape, i):
                    literal = (kind == "f" and rule.doubled
                               and line.startswith(rule.opens, i + 1))
                    i += 1 if literal else 2
                elif line.startswith(closer, i):
                    i += len(closer)
                    stack.pop()
                    if not stack:
                        return True, row, i, found, comments
                elif c == nest:
                    stack.append(stack[-1])
                    i += 1
                else:
                    i += 1
                continue
            if kind == ":":
                if c == "{":
                    stack.append(_Text("{", "}"))
                elif c == "}":
                    stack.pop()
                i += 1
                continue
            inner = _string_at(line, i, delims, rule, syntax)
            if inner:
                stack.append(inner)
                i += inner.width
                continue
            opened = next((b for b in blocks if not b.line_start
                           and line.startswith(b.open, i)), None)
            if opened:
                e, _ = _find_block_end(line, i + len(opened.open), opened, 1)
                if e == -1:
                    return False, row, n, found, comments
                comments.append((row, i, e))
                i = e
                continue
            if any(line.startswith(m, i)
                   and _is_comment_start(line, i, m, code_syntax)
                   for m in line_markers):
                comments.append((row, i, n))
                break   # 式は次の行へ続く
            if regex_literals and c == "/":
                e = _js_regex_end(line, i)
                if e != -1:
                    i = e
                    continue
            if c in "([{":
                stack.append(_Text("(", ")]}"["([{".index(c)]))
            elif c == closer:
                stack.pop()
            elif c in ")]}":
                return False, row, i, found, comments
            elif c == ":" and kind == "{" and rule.format:
                stack[-1] = _Text(":", "}")
            i += 1
        # =begin などの行まで来たら、文字列の開始を読み違えている
        if (row + 1 == len(bodies) or not stack[-1].multiline
                or any(b.line_start and _matches_line_start(bodies[row + 1], m)
                       for b in blocks for m in (b.open, b.close))):
            return False, row, n, found, comments
        row += 1
        i = 0


def _blank(chars, start, end, comments, row):
    """字のリスト chars の範囲を空白にする。row 行にある comments は残す。"""
    kept = [(s, chars[s:e]) for r, s, e in comments if r == row]
    chars[start:end] = " " * (end - start)
    for s, text in kept:
        chars[s:s + len(text)] = text


def _line_block_end(bodies, row, blocks):
    """row 行が行頭のブロックコメントの開始なら、終了の次の行を返す。"""
    for b in blocks:
        if b.line_start and _matches_line_start(bodies[row], b.open):
            return next((k + 1 for k in range(row, len(bodies))
                         if _matches_line_start(bodies[k], b.close)), len(bodies))
    return None


def _continued_end(bodies, row, quote):
    """行末の「\\」で row 行から続く文字列の終わりを (行, 桁) で返す。なければ None。"""
    for k in range(row + 1, len(bodies)):
        line = bodies[k]
        i = 0
        while i < len(line):
            if line[i] == quote:
                return k, i + 1
            i += 2 if line[i] == "\\" else 1
        if i == len(line):   # 「\\」で終わらない行
            return None
    return None


def mask_multiline_strings(bodies, lang, delims, syntax=DEFAULT_SYNTAX,
                           regex_literals=False, interpolation=None):
    """複数行文字列と、式を埋め込んだ文字列を空白に置き換えた行を返す。

    行単位の引用符判定では、複数行文字列の中の # や // をコメントと誤認して
    実行時の文字列を書き換えてしまうため、コメント抽出の前に取り除く。式の中に
    外側と同じ引用符がある文字列も同じ理由で取り除く。桁位置は維持する。
    delims は {区切り: バックスラッシュエスケープの有無}。

    ファイルの終わりまで閉じない区切りは文字列の開始ではない(JSX の本文にある
    「`」など)。以降のコメントをすべて見落とさないよう、その行から判定し直す。
    """
    line_markers, block = lang[0], lang[1]
    blocks = [b for b in _block_comments(block) if not b.line_start]
    line_blocks = [b for b in _block_comments(block) if b.line_start]
    out = []
    ignored = {}      # 閉じないと分かった区切り → それ以降を無視する位置
    in_str = None     # 文字列の中なら、その開始の区切り
    opened_at = None  # in_str の (行, 桁) と、その行頭での状態
    active = None
    depth = 0
    row = 0
    rule = interpolation
    # 式を埋め込んだ文字列を探し始める位置。閉じないと分かった範囲を何度も
    # 調べると、長い行やファイルで2乗時間になる
    resume = (0, 0)
    bodies = list(bodies)
    while row < len(bodies):
        line = bodies[row]
        end = None if in_str or active else _line_block_end(bodies, row, line_blocks)
        if end is not None:   # =begin の中の引用符は、文字列の開始ではない
            out += bodies[row:end]
            row = end
            continue
        row_state = (in_str, opened_at, active, depth)
        chars = list(line)
        n = len(line)
        i = 0
        quote = None
        quote_pos = 0
        dead = ""   # この行では文字列の開始とみなさない引用符
        while i < n or quote:
            if i >= n:
                end = _continued_end(bodies, row, quote) if i > n else None
                if end:
                    _blank(chars, quote_pos, n, (), row)
                    for k in range(row, end[0] + 1):
                        body = list(bodies[k])
                        _blank(body, quote_pos if k == row else 0,
                               end[1] if k == end[0] else len(body), (), k)
                        bodies[k] = "".join(body)
                    i = n
                    quote = None
                    continue
                # 行末まで閉じない引用符は文字列ではない(JSX の Don't など)。
                # 以降の複数行文字列を見落とさないよう、その直後から判定し直す
                dead += quote
                i = quote_pos + 1
                quote = None
                continue
            if in_str:
                if delims[in_str] and line[i] == "\\":
                    chars[i] = " "
                    if i + 1 < n:
                        chars[i + 1] = " "
                    i += 2
                elif line.startswith(in_str, i):
                    for k in range(i, i + len(in_str)):
                        chars[k] = " "
                    i += len(in_str)
                    in_str = None
                else:
                    chars[i] = " "
                    i += 1
                continue
            if active:
                e, depth = _find_block_end(line, i, active, depth)
                if e == -1:
                    break
                i = e
                active = None
                continue
            if quote:
                if line[i] == "\\" and quote not in syntax.raw_quotes:
                    i += 2
                    continue
                if line[i] == quote:
                    quote = None
                i += 1
                continue
            if rule and (row, i) >= resume:
                string = _string_at(line, i, delims, rule, syntax)
                if string and (string.kind == "f" or string.masked):
                    closed, end_row, end, found, comments = _interpolated_end(
                        bodies, row, i, delims, rule, lang, syntax,
                        regex_literals)
                    if not closed:
                        resume = (end_row, end)
                    elif end_row > row:
                        # 続きの行は、読み直しても文字列の途中と分かるように、
                        # 元の行も書き換えておく
                        _blank(chars, i, n, comments, row)
                        for k in range(row, end_row + 1):
                            body = list(bodies[k])
                            _blank(body, i if k == row else 0,
                                   end if k == end_row else len(body),
                                   comments, k)
                            bodies[k] = "".join(body)
                        i = n
                        continue
                    elif found:
                        _blank(chars, i, end, comments, row)
                        i = end
                        continue
            if rule and rule.ruby and _is_ruby_char(line, i):
                chars[i] = " "
                i += 1
                continue
            opener = next((d for d in delims if line.startswith(d, i)), None)
            if opener and (opener not in ignored or (row, i) < ignored[opener]):
                for k in range(i, i + len(opener)):
                    chars[k] = " "
                in_str = opener
                opened_at = (row, i, row_state)
                i += len(opener)
                continue
            # Lua の --[[ を行コメントと誤認しないよう、ブロックを先に判定する
            opened = next((b for b in blocks if line.startswith(b.open, i)),
                          None)
            if opened:
                i += len(opened.open)
                active, blocks = _check_nesting(bodies, row, i, opened, blocks)
                depth = 1
                continue
            marker = next((m for m in line_markers if line.startswith(m, i)),
                          None)
            if marker:
                if _is_comment_start(line, i, marker, syntax):
                    stop = (line.find(syntax.line_end, i) if syntax.line_end
                            else -1)
                    if stop == -1:
                        break
                    i = stop
                    marker = syntax.line_end
                i += len(marker)
                continue
            if regex_literals and line[i] == "/":
                e = _js_regex_end(line, i)
                if e != -1:
                    for k in range(i, e):
                        chars[k] = " "
                    i = e
                    continue
            if line[i] in "\"'" and line[i] not in dead:
                quote = line[i]
                quote_pos = i
            i += 1
        out.append("".join(chars))
        row += 1
        if row == len(bodies) and in_str:
            start_row, col, state = opened_at
            ignored[in_str] = (start_row, col)
            in_str, opened_at, active, depth = state
            del out[start_row:]
            row = start_row
    return out


_FILL = "x"   # シェルの引用符の中身を置き換える字(直後の # は語の途中になる)
_SHELL_MAX_RETRIES = 20


def mask_shell(bodies):
    """シェルの引用符の中身とヒアドキュメントを取り除いた行を返す。

    どちらも実行時のデータなので、中の # をコメントとして書き換えない。桁位置を
    保つため、引用符の中身は _FILL に置き換える。ヒアドキュメントの中身は空行に
    する。"$( … )" と "`…`" の中はコマンドなので、引用符の外として扱う。"${…}" の
    中の引用符は、外側の終わりではなく内側の文字列とみなす。引用符の外の ${…} も
    値なので取り除く。

    ファイルの終わりまで閉じない引用符は、複数行の文字列とみなさない。その行は
    元のまま残し(行単位の判定に任せる)、次の行から続ける。
    """
    rows_of = {False: {}, True: {}}   # <<- かどうか → {終端の語: 行番号}
    for i, line in enumerate(bodies):
        rows_of[False].setdefault(line, []).append(i)
        rows_of[True].setdefault(line.lstrip("\t"), []).append(i)

    out = list(bodies)
    single_line = set()   # 引用符が閉じないと分かった行
    retries = 0
    stack = []            # 入れ子の [種類, 開始行, 括弧の深さ]
    row = 0
    while row < len(bodies):
        line = bodies[row]
        n = len(line)
        chars = list(line)
        heredocs = []
        i = 0
        while i < n:
            c = line[i]
            kind = stack[-1][0] if stack else "("
            if kind not in "(`":
                width = 1
                if c == "\\" and kind != "'":
                    width = 2
                elif c == kind[-1]:
                    stack.pop()
                elif kind not in ('"', "${}", "$ {}"):
                    pass
                elif kind == "$ {}" and c == "'":
                    stack.append([c, row, 0])
                elif line.startswith("$(", i) and not line.startswith("$((", i):
                    stack.append(["(", row, 1])
                    width = 2
                elif line.startswith("${", i):
                    stack.append(["$ {}" if kind == "$ {}" else "${}", row, 0])
                    width = 2
                elif c in '"`':
                    stack.append([c, row, 0])
                for k in range(i, min(n, i + width)):
                    chars[k] = _FILL
                i += width
                continue
            if c == "\\":
                for k in range(i, min(n, i + 2)):
                    chars[k] = _FILL
                i += 2
                continue
            if line.startswith("${", i):
                stack.append(["$ {}", row, 0])   # 引用符の外では「'」も引用符
                chars[i] = chars[i + 1] = _FILL
                i += 2
                continue
            if c == "`" and kind == "`":
                chars[i] = _FILL
                stack.pop()
                i += 1
                continue
            if c in "\"'":
                # $'…' の中では、'…' と違って「\\」がエスケープになる
                ansi = c == "'" and i > 0 and chars[i - 1] == "$"
                stack.append(["$'" if ansi else c, row, 0])
                chars[i] = _FILL
            elif c == "#" and _is_comment_start(chars, i, "#", _SHELL_SYNTAX):
                end = line.find("`", i) if kind == "`" else -1
                if end == -1:
                    break
                for k in range(i, end):   # 「`」の手前で終わるコメント
                    chars[k] = _FILL
                i = end
                continue
            elif line.startswith("<<<", i):
                i += 3
                continue
            elif c == "<":
                m = _SHELL_HEREDOC_RE.match(line, i)
                if m:
                    for k in range(m.start(2), m.end()):
                        chars[k] = _FILL
                    word = _SHELL_WORD_QUOTES_RE.sub(
                        lambda q: q[1] or q[2] or q[3] or "", m.group(2))
                    if not word.isdigit():   # 算術式のシフト(1 << 2)
                        heredocs.append((bool(m.group(1)), word))
                    i = m.end()
                    continue
            elif stack and c == "(":
                stack[-1][2] += 1
            elif stack and c == ")":
                stack[-1][2] -= 1
                if stack[-1][2] == 0:
                    stack.pop()
            i += 1
        out[row] = "".join(chars)
        if stack and (row in single_line or retries >= _SHELL_MAX_RETRIES):
            out[row] = line
            stack = []
        row += 1
        # 終端の行が見つからない「<<」(変数を使うシフトなど)は対象にしない
        for dash, word in heredocs:
            rows = rows_of[dash].get(word, ())
            k = bisect.bisect_left(rows, row)
            if k < len(rows):
                for j in range(row, rows[k]):
                    out[j] = ""
                row = rows[k] + 1
        if row >= len(bodies) and stack:
            retries += 1
            row = stack[0][1]
            single_line.add(row)
            out[row:] = bodies[row:]
            stack = []
    return out


def mask_heredocs(bodies, lang, ext):
    """Ruby と PHP のヒアドキュメントの中身を空行に置き換えた行を返す。

    中身は実行時のデータなので、# で始まる行をコメントとして書き換えない。
    終端の行が見つからない「<<」(配列への追加など)は対象にしない。
    """
    is_php = ext == ".php"
    syntax = SYNTAX.get(ext, DEFAULT_SYNTAX)
    # 終端の語 → 行番号。indented は字下げを許す場合のもの
    exact, indented = {}, {}
    for i, line in enumerate(bodies):
        exact.setdefault(line, []).append(i)
        if is_php:   # 「EOT;」「EOT)」のように記号が続いてよい
            m = _LEADING_WORD_RE.match(line)
            word = m.group(1) if m else ""
        else:
            word = line.strip()
        indented.setdefault(word, []).append(i)
    out = list(bodies)
    i = 0
    while i < len(bodies):
        line = bodies[i]
        end = _line_block_end(bodies, i, _block_comments(lang[1]))
        if end is not None:
            i = end
            continue
        i += 1
        if "<<" not in line:
            continue
        masked = mask_multiline_strings([line], lang, {}, syntax,
                                        interpolation=INTERPOLATIONS[ext])
        comment = find_marker(masked[0], "#", 0, syntax=syntax)
        for m in (_PHP_HEREDOC_RE if is_php else _RUBY_HEREDOC_RE).finditer(line):
            if comment != -1 and m.start() > comment:
                break
            word = m.group(2) if is_php else m.group(3)
            loose = is_php or m.group(1)
            rows = (indented if loose else exact).get(word, ())
            k = bisect.bisect_left(rows, i)
            if k < len(rows):
                for j in range(i, rows[k]):
                    out[j] = ""
                i = rows[k] + 1
    return out


def mask_php_html(bodies):
    """PHP のタグの外にある HTML を空白に置き換えた行を返す。

    タグが1つもないファイルは、Blade などの HTML と分かれば全体を対象外にし、
    そうでなければ全体を PHP のコード(の断片)とみなす。文字列やブロック
    コメントの中の「?>」では、コードは終わらない。
    """
    text = "\n".join(bodies)
    m = _PHP_OPEN_RE.search(text)
    if not m:
        return [""] * len(bodies) if _PHP_TEMPLATE_RE.search(text) else bodies
    parts = []
    pos = 0
    while m:
        parts.append(_NOT_NEWLINE_RE.sub(" ", text[pos:m.end()]))
        pos = m.end()
        end = next((x for x in _PHP_TOKEN_RE.finditer(text, pos)
                    if x.group() == "?>"), None)
        if not end:
            break
        parts.append(text[pos:end.end()])   # 「?>」は行コメントの終わりになる
        pos = end.end()
        m = _PHP_OPEN_RE.search(text, pos)
    rest = text[pos:]
    parts.append(rest if m else _NOT_NEWLINE_RE.sub(" ", rest))
    # 行コメントの後ろの HTML をコメントに含めないよう、末尾の空白は残さない
    return [line.rstrip() if line != body else line
            for line, body in zip("".join(parts).split("\n"), bodies)]


def _yaml_quote_end(bodies, row, col):
    """bodies[row][col] の引用符が閉じる位置を (行, 直後の桁) で返す。なければ None。"""
    token = _YAML_QUOTE_RES[bodies[row][col]]
    col += 1
    while row < len(bodies):
        m = token.match(bodies[row], col)
        if m.group(1):
            return row, m.end()
        row += 1
        col = 0
    return None


def _yaml_flow_end(bodies, row, col):
    """bodies[row][col] の「{」か「[」で始まるフロー形式を読む。

    戻り値は (行, 直後の桁, 行をまたぐ引用符の範囲 [(行, 開始, 終了)])。閉じない
    ときは None。
    """
    depth = 0
    quotes = []
    first = row
    while row < len(bodies):
        line = bodies[row]
        if row > first and _YAML_DOCUMENT_RE.match(line):
            return None
        while col < len(line):
            m = _YAML_FLOW_STEP_RE.match(line, col)
            col = m.end()
            if m.group(2):
                depth += 1
            elif m.group(3):
                depth -= 1
                if depth == 0:
                    return row, col, quotes
            elif m.group(4):
                end = _yaml_quote_end(bodies, row, m.start())
                if not end:
                    return None
                if end[0] > row:
                    quotes.append((row, m.start(), len(line)))
                    quotes += [(k, 0, len(bodies[k])) for k in range(row + 1, end[0])]
                    quotes.append((end[0], 0, end[1]))
                row, col = end
                line = bodies[row]
        row += 1
        col = 0
    return None


# YAML の、行をまたぐ部分。
#   blocks : ブロックスカラーの行番号の集合
#   quoted : 引用符で囲んだ値の範囲 {行: (開始, 終了)}。開始の行も含む
#   flows  : フロー形式の範囲 [((開始の行, 桁), (終了の行, 桁))]。1行のものも含む
#   inner  : フロー形式の中の、行をまたぐ引用符の範囲 [(行, 開始, 終了)]
YamlParts = namedtuple("YamlParts", ["blocks", "quoted", "flows", "inner"])


def yaml_parts(bodies):
    """YAML の、行単位では読めない部分を YamlParts で返す。"""
    blocks, quoted, flows, inner = set(), {}, [], []
    failures = 0
    i = 0
    while i < len(bodies):
        b = bodies[i]
        i += 1
        if b.lstrip().startswith("#"):
            continue
        marks = _YAML_MARKS_RE.match(b)
        m = _YAML_KEY_RE.match(b)
        start = _YAML_PROPS_RE.match(b, max(m.end() if m else 0, marks.end())).end()
        if b[start:start + 1] in ("'", '"'):
            end = _yaml_quote_end(bodies, i - 1, start)
            if end and end[0] >= i:
                quoted[i - 1] = (start, len(b))
                for k in range(i, end[0]):
                    quoted[k] = (0, len(bodies[k]))
                quoted[end[0]] = (0, end[1])
                i = end[0] + 1
            continue
        if b[start:start + 1] in ("{", "[") and failures < _YAML_MAX_RETRIES:
            end = _yaml_flow_end(bodies, i - 1, start)
            if end:
                flows.append(((i - 1, start), end[:2]))
                inner += end[2]
                i = end[0] + 1
            else:   # 閉じない括弧で、残りの行を見落とさない
                failures += 1
            continue
        block = _YAML_BLOCK_RE.fullmatch(b, start)
        if not block:
            continue
        if m:
            parent = marks.end()
        elif marks.group().strip():
            parent = (-1 if marks.group().startswith("---")
                      else len(marks.group().rstrip()) - 1)
        else:
            continue
        # 本文の字下げ。数字の指定がなければ、最初の空でない行で決まる
        indent = max(parent, 0) + int(block.group(1)) if block.group(1) else None
        while i < len(bodies):
            width = len(bodies[i]) - len(bodies[i].lstrip())
            if bodies[i].strip():
                if (width <= parent or (indent is not None and width < indent)
                        or _YAML_DOCUMENT_RE.match(bodies[i])):
                    break
                indent = width if indent is None else indent
                blocks.add(i)
            i += 1
    return YamlParts(blocks, quoted, flows, inner)


@functools.lru_cache(maxsize=None)
def _token_re(ext, markers, opens, multiline):
    """TOKEN_RULES とコメントの記号を、1つの正規表現にまとめる。"""
    rule = TOKEN_RULES[ext]
    parts = [("block", "|".join(map(re.escape, opens))), ("raw", rule.raw),
             ("skipped", rule.skipped),
             ("string", r"\"(?:[^\"\\]|\\.)*+(?P<end>\")?"
              if rule.strings and multiline else None),
             ("masked", rule.masked), ("kept", rule.kept),
             ("line", "|".join(map(re.escape, markers))),
             ("single", _LINE_STRING if rule.strings and not multiline else None)]
    return re.compile("|".join("(?P<%s>%s)" % p for p in parts if p[1]), re.DOTALL)


def mask_tokens(bodies, lang, ext):
    """TOKEN_RULES の字句を空白に置き換えた行を返す。桁位置は維持する。

    ファイルの終わりまで閉じない文字列は、引用符の読み違いとみなして残す。
    """
    rule = TOKEN_RULES[ext]
    syntax = SYNTAX.get(ext, DEFAULT_SYNTAX)
    blocks = {b.open: b for b in _block_comments(lang[1])}
    opens = tuple(sorted(blocks, key=len, reverse=True))
    token_re = _token_re(ext, tuple(lang[0]), opens, True)
    text = "\n".join(bodies)
    parts = []
    done = pos = 0
    missing = set()   # 以降に現れないと分かった終わりの記号
    m = token_re.search(text)
    while m:
        kind, start, pos = m.lastgroup, m.start(), m.end()
        if kind in ("raw", "skipped", "block"):
            end = -1
            if kind == "block":
                closer = blocks[m.group()].close
                if blocks[m.group()].nested and "nested" not in missing:
                    depth = 1
                    for x in _nesting_re(blocks[m.group()]).finditer(text, pos):
                        depth += 1 if x.group(1) else -1
                        if depth == 0:
                            end = x.start()
                            break
                    else:   # 閉じなければ、以降は入れ子を数えない
                        missing.add("nested")
            else:
                closer = rule.closer(m.group())
            if end == -1 and closer not in missing:
                end = text.find(closer, pos)
            if end == -1:
                missing.add(closer)
            else:
                pos = end + len(closer)
                if kind == "raw":
                    parts += (text[done:start],
                              _NOT_NEWLINE_RE.sub(" ", text[start:pos]))
                    done = pos
        elif kind in ("string", "end") and not m.group("end"):
            # 閉じない引用符の後は、行をまたぐ文字列を探さない
            token_re = _token_re(ext, tuple(lang[0]), opens, False)
            pos = start
        elif kind in ("string", "end", "masked"):
            parts += (text[done:start], _NOT_NEWLINE_RE.sub(" ", m.group()))
            done = pos
        elif kind == "line" and _is_comment_start(text, start, m.group(), syntax):
            pos = text.find("\n", pos)
            while pos != -1 and syntax.continued and text[pos - 1] == "\\":
                pos = text.find("\n", pos + 1)
            if pos == -1:
                break
        m = token_re.search(text, pos)
    parts.append(text[done:])
    return "".join(parts).split("\n")


def _file_lang(bodies, lang, ext):
    """ファイルの内容に合わせて EXT_LANG の規則を補う(Lua の --[===[ など)。"""
    if ext != ".lua":
        return lang
    levels = {m.group(1) for b in bodies for m in _LUA_COMMENT_RE.finditer(b)}
    return (lang[0], tuple(("--[%s[" % x, "]%s]" % x)
                           for x in sorted(levels | {""})))


def mask_strings(bodies, lang, ext):
    """コメント抽出の前に、行単位では読めない文字列を拡張子に応じて取り除く。"""
    syntax = SYNTAX.get(ext, DEFAULT_SYNTAX)
    if ext in SHELL_EXTS:
        return mask_shell(bodies)
    if ext in (".yml", ".yaml"):
        parts = yaml_parts(bodies)
        bodies = ["" if i in parts.blocks else b for i, b in enumerate(bodies)]
        for i, start, end in (
                [(i, s, e) for i, (s, e) in parts.quoted.items()] + parts.inner):
            bodies[i] = (bodies[i][:start] + _FILL * (end - start)
                         + bodies[i][end:])
        return bodies
    if ext in TOKEN_RULES:
        bodies = mask_tokens(bodies, lang, ext)
    if ext in CSS_URL_EXTS:
        bodies = [_CSS_URL_RE.sub(lambda m: " " * len(m.group()), b)
                  for b in bodies]
    if ext in (".rb", ".php"):
        bodies = mask_heredocs(bodies, lang, ext)
    if ext == ".php":
        bodies = mask_php_html(bodies)
    if ext == ".rb" and "__END__" in bodies:   # 以降はデータ
        end = bodies.index("__END__")
        bodies = bodies[:end] + [""] * (len(bodies) - end)
    delims = MULTILINE_STRINGS.get(ext, {})
    interpolation = INTERPOLATIONS.get(ext)
    if delims or interpolation or ext in CONTINUED_STRING_EXTS:
        return mask_multiline_strings(bodies, lang, delims, syntax,
                                      ext in REGEX_LITERAL_EXTS, interpolation)
    return bodies


def _md_inline_code_spans(line):
    """Markdown のインラインコード(同じ長さのバッククォートの組)の範囲を返す。"""
    runs = [m.span() for m in _MD_BACKTICKS_RE.finditer(line)]
    by_length = {}
    for idx, (s, e) in enumerate(runs):
        by_length.setdefault(e - s, []).append(idx)
    out = []
    i = 0
    while i < len(runs):
        same = by_length[runs[i][1] - runs[i][0]]
        k = bisect.bisect_right(same, i)
        if k < len(same):
            out.append((runs[i][0], runs[same[k]][1]))
            i = same[k] + 1
        else:
            i += 1
    return out


def _json_key_spans(line):
    """行内の JSON のキー(直後に「:」がある文字列)の範囲を返す。"""
    return [m.span(1) for m in _JSON_STRING_RE.finditer(line) if m.group(2)]


# Markdown のコードフェンス。quotes は外側の引用「>」の数、col は字下げの桁
MdFence = namedtuple("MdFence", ["char", "length", "quotes", "col"])


def _md_open_fence(line):
    """行がコードフェンスの開始なら MdFence を返す。"""
    m = _MD_FENCE_RE.match(line)
    if not m or (m.group(2)[0] == "`" and "`" in m.group(3)):
        return None
    prefix = m.group(1)
    col = len(prefix.rpartition(">")[2].expandtabs(4))
    return MdFence(m.group(2)[0], len(m.group(2)), prefix.count(">"), col)


def _md_fence_state(line, fence):
    """フェンス内の行の状態を返す("code" / "close"=終了行 / "outside"=対象外)。

    引用やリストの中のフェンスは、閉じなくても引用やリストと一緒に終わる。
    """
    pos = 0
    for _ in range(fence.quotes):
        m = _MD_QUOTE_RE.match(line, pos)
        if not m:
            return "outside"
        pos = m.end()
    rest = line[pos:]
    text = rest.strip()
    if not text:
        return "code"
    col = len(rest[:len(rest) - len(rest.lstrip())].expandtabs(4))
    if col < fence.col - 3:
        return "outside"
    if (col <= fence.col + 3 and len(text) >= fence.length
            and not text.strip(fence.char)):
        return "close"
    return "code"


def _md_slug(text):
    """見出しの文字列から、自動で付くアンカー名(GitHub の規則)を求める。"""
    text = _MD_LINK_TEXT_RE.sub(r"\1", text).strip().lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def _md_heading_names(lines):
    """見出しに付くアンカー名の候補を返す。先頭が、重複時に番号の付く名前。"""
    text = " ".join(lines)
    m = _MD_HEADING_ID_RE.search(text)
    if m:   # {#名前} の指定
        text = text[:m.start()]
    names = [_md_slug(text), _md_slug("".join(lines)),
             _md_slug(re.sub(r"(?<!\w)_+|_+(?!\w)", "", text))]
    return names + [m.group(1).lower()] if m else names


def _md_loose_name(name):
    return re.sub(r"[\W_]", "", name)


def _md_anchor_spans(bodies, headings, anchors, out):
    """ページ内リンクと見出しが、--fix の後も一致するよう保護範囲を調整する。

    headings は [(行indexの一覧, 見出しの各行)]、anchors は
    [(行index, (start, end), 直せるか)]。リンク先は見出しと一緒に直す。片方しか
    直せないときは、どちらも直さない。対応する見出しが分からないリンクがあれば、
    文字が同じ見出しも直さない。
    """
    rows = {}    # アンカー名 → 見出しの番号
    loose = {}   # 記号を除いた名前 → 見出しの番号の一覧
    counts = {}
    for k, (_rows, lines) in enumerate(headings):
        names = _md_heading_names(lines)
        n = counts.get(names[0], 0)
        counts[names[0]] = n + 1
        rows.setdefault("%s-%d" % (names[0], n) if n else names[0], k)
        for name in names[1:]:
            rows.setdefault(name, k)
        for name in {_md_loose_name(x) for x in names}:
            loose.setdefault(name, []).append(k)
    links = {}
    for i, (s, e), fixable in anchors:
        target = bodies[i][s:e].strip("<>\\\"'")[1:]
        name = urllib.parse.unquote(target).lower()
        links.setdefault(name, []).append((i, s, e, fixable and name == target.lower()))
    # コードや URL を含む見出しは一部しか直せず、リンクと一致しなくなる
    partial = {k for k, (used, _lines) in enumerate(headings)
               if any(i in out for i in used)}
    blocked = set()
    waiting = {}   # 見出しと一緒に直すリンク
    for name, found in links.items():
        k = rows.get(name)
        if k is not None and all(x[3] for x in found):
            waiting[name] = k
            continue
        for i, s, e, _fixable in found:
            out.setdefault(i, []).append((s, e))
        # 対応が分からないのは、対象外の書き方の見出しか、別の場所の id
        blocked.update([k] if k is not None
                       else loose.get(_md_loose_name(name), ()))
    blocked.update(partial.intersection(waiting.values()))
    # 直すと別の見出しと同じ名前になるなら、番号が変わってリンク先がずれる
    linked = {rows[name] for name in links if name in rows}
    same = {}   # 直した後の名前 → {今の名前: 見出しの番号の一覧}
    for k, (_rows, lines) in enumerate(headings):
        name = _md_heading_names(lines)[0]
        new = "".join(MAP.get(c, c) for c in name)
        same.setdefault(new, {}).setdefault(name, []).append(k)
    for new, group in same.items():
        members = [k for found in group.values() for k in found]
        if len(group) > 1 and not linked.isdisjoint(members):
            blocked.update(k for name, found in group.items() if name != new
                           for k in found)
    for name, k in waiting.items():
        if k in blocked:
            for i, s, e, _fixable in links[name]:
                out.setdefault(i, []).append((s, e))
    for k, (used, _lines) in enumerate(headings):
        if k in blocked:
            for i in used:
                out.setdefault(i, []).append((0, len(bodies[i])))


def _url_spans(line, is_csv):
    """行内の URL の範囲を返す。

    「https://a.jpを参照」のように本文が続くことがあるため、かなの手前で終える。
    ただし、かなの後にもパスの区切りがあれば URL の途中とみなす。引用符や <…> で
    囲んだ URL は、閉じる記号までを範囲とする。
    """
    out = []
    fields = None
    runs = {}        # 規則 → (URL に使える字が続く終わり, 最後の区切り)
    tail = (-1, -1, None)   # 同じ範囲のかなを探し直さないための記録
    m = _URL_START_RE.search(line)
    while m:
        s, e = m.span()
        end = e
        closer = _URL_CLOSERS.get(line[s - 1:s])
        if closer:
            end = _URL_QUOTED_RE.match(line, e).end()
            if line[end:end + 1] != closer:
                closer = None
        if not closer:
            rest_re = _URL_REST_RE
            if is_csv:   # 「,」は、引用符で囲んだ欄の中なら URL の一部
                if fields is None:
                    fields = [x.span() for x in _CSV_QUOTED_RE.finditer(line)]
                k = bisect.bisect_right(fields, (s, len(line))) - 1
                if k < 0 or s >= fields[k][1]:
                    rest_re = _CSV_URL_REST_RE
            if runs.get(rest_re, (0, 0))[0] <= e:
                end = rest_re.match(line, e).end()
                runs[rest_re] = (end, max(line.rfind(c, e, end) for c in "/?#&="))
            end, last_mark = runs[rest_re]
            host = _URL_HOST_RE.match(line, e, end)
            last = e
            if not _URL_KANA_RE.search(host.group()) or _URL_IDN_RE.fullmatch(host.group()):
                last = max(host.end(), last_mark)
            if tail[:2] != (last, end):
                tail = (last, end, _URL_KANA_RE.search(line, last, end))
            kana = tail[2]
            if kana:
                end = kana.start()
        if end > e:
            out.append((s, end))
        m = _URL_START_RE.search(line, max(end, e))
    return out


def _html_attr_spans(text, multiline=False):
    """タグの中の、リンクや名前を持つ属性の値の範囲を返す。

    multiline なら、行をまたぎ、閉じているタグだけを対象にする。
    """
    return [m.span(1) for tag in _HTML_TAG_RE.finditer(text)
            if not multiline or ("\n" in tag.group() and text[tag.end():tag.end() + 1] == ">")
            for m in _HTML_TAG_ATTR_RE.finditer(text, *tag.span()) if m.group(1)]


def _closed_ranges(text, open_re, closer):
    """open_re の開始から、対応する終わりまでの中の範囲を返す。

    終わりは、開始の記号の1つ目のグループを closer に当てはめた文字列。閉じて
    いないものは含めない。
    """
    out = []
    pos = 0
    unclosed = set()
    for m in open_re.finditer(text):
        name = m.group(1).lower()
        if m.start() < pos or name in unclosed:
            continue
        end = re.compile(re.escape(closer % name), re.I).search(text, m.end())
        if end:
            out.append((m.end(), end.start()))
            pos = end.end()
        else:
            unclosed.add(name)
    return out


def _rst_code_rows(bodies):
    """reStructuredText のコードブロック(code-block や「::」の後)の行番号を返す。"""
    rows = set()
    indent = None
    options = False   # ディレクティブの「:caption:」などが続いている
    for i, b in enumerate(bodies):
        if not b.strip():
            options = False
            continue
        if indent is not None:
            if len(b) - len(b.lstrip()) > indent:
                if not (options and _RST_OPTION_RE.match(b)):
                    rows.add(i)
                    options = False
                continue
            indent = None
        m = _RST_CODE_RE.fullmatch(b)
        if m:
            indent = len(m.group(1))
            options = True
    return rows


def _adoc_code_rows(bodies):
    """AsciiDoc のコードブロック(「----」など)の行番号を返す。"""
    rows = set()
    stripped = [b.rstrip() for b in bodies]
    last = {b: i for i, b in enumerate(stripped)}
    i = 0
    while i < len(bodies):
        b = stripped[i]
        before = stripped[i - 1] if i else ""
        if _ADOC_SOURCE_RE.fullmatch(b) and i + 1 < len(bodies):
            if not _ADOC_BLOCK_RE.fullmatch(stripped[i + 1]) \
                    and not stripped[i + 1].startswith("."):
                i += 1   # 区切りのない、空行までのコード
                while i < len(bodies) and stripped[i]:
                    rows.add(i)
                    i += 1
                continue
        elif _ADOC_BLOCK_RE.fullmatch(b) and not (
                # 2行で書く見出しの下線
                before and before[0] not in ".[" and abs(len(before) - len(b)) <= 2):
            close = b if b[0] != "`" else re.match("`+", b).group()
            if last.get(close, -1) > i:
                end = stripped.index(close, i + 1)
                rows.update(range(i + 1, end))
                i = end
        i += 1
    return rows


def _doc_code_spans(bodies, ext):
    """Markdown 以外の文書の、コードの部分を (行index, start, end) で返す。"""
    rows = (_rst_code_rows(bodies) if ext == ".rst" else
            _adoc_code_rows(bodies) if ext == ".adoc" else ())
    for i in rows:
        yield i, 0, len(bodies[i])
    unit = [(i, 0, len(b)) for i, b in enumerate(bodies) if i not in rows]
    text, heads = _join_unit(bodies, unit)
    if ext == ".html":
        found = _closed_ranges(text, _HTML_PRE_RE, "</%s")
    else:
        found = [m.span(m.lastindex) for m in _DOC_CODE_RES[ext].finditer(text)]
        if ext == ".tex":
            found += _closed_ranges(text, _TEX_VERBATIM_RE, "\\end{%s}")
    for a, z in found:
        yield from _locate(unit, heads, a, z)


def _md_front_matter(bodies):
    """Markdown の先頭にあるフロントマターの行数を返す(なければ 0)。"""
    if len(bodies) < 2 or bodies[0].rstrip() not in ("---", "+++") \
            or not _MD_FRONT_RE.match(bodies[1]):
        return 0
    for i in range(1, len(bodies)):
        if bodies[i].rstrip() in (bodies[0].rstrip(), "..."):
            return i + 1
    return 0


def _rst_toctree_rows(bodies):
    """reStructuredText の toctree に並ぶファイル名の行番号を返す。"""
    rows = set()
    indent = None
    for i, b in enumerate(bodies):
        m = _RST_TOCTREE_RE.match(b)
        if m:
            indent = len(m.group(1))
        elif indent is not None and b.strip():
            if len(b) - len(b.lstrip()) <= indent:
                indent = None
            else:
                rows.add(i)
    return rows


def _json_reference_spans(bodies):
    """JSON の値のうち、キーやファイルを指すものを (行index, start, end) で返す。

    "required": ["名前"] や "$ref" は、保護しているキーと一致する必要がある。自分の
    キーと同じ値は、未翻訳の訳文などなので含めない。
    """
    strings = [(i, m) for i, b in enumerate(bodies) if not b.isascii()
               for m in _JSON_STRING_RE.finditer(b)]
    keys = {m.group(1) for _i, m in strings if m.group(2)}
    own = None
    for i, m in strings:
        text = m.group(1)
        if m.group(2):
            own = text
            continue
        if not text.isascii() and ((text in keys and text != own)
                                   or _JSON_PATH_RE.fullmatch(text[1:-1])):
            yield i, m.start(1), m.end(1)
        own = None


def protected_spans(bodies, ext, name="", code=None):
    """--fix で書き換えない領域を {行index: [(start, end)]} で返す。

    URL・リンク先・Markdown のコード・HTML の id や class・CSS・スクリプト・JSON の
    キーは、書き換えるとリンクやプログラムの動作を壊すため、検出のみ行い修正しない。
    見出しへのページ内リンクだけは、見出しと一緒に直す。name はファイル名で、
    「./a.md#見出し」のような自分自身へのリンクの判定に使う。code に list を渡すと、
    Markdown のコードの範囲 (行index, start, end) を加える。
    """
    is_md = ext == ".md"
    is_html = ext == ".html"
    file_ref_re = _FILE_REF_RES.get(ext)
    toctree = _rst_toctree_rows(bodies) if ext == ".rst" else ()
    out = {}
    fence = None
    paragraph = []   # インラインコードは段落の中で行をまたげる
    para_depth = 0   # 段落の引用「>」の深さ
    headings = []
    anchors = []
    md_rows = []     # フェンスの外の行
    code = [] if code is None else code
    front = _md_front_matter(bodies) if is_md else 0
    front_list = False   # フロントマターの aliases: などの一覧の中

    def end_paragraph():
        text, heads = _join_unit(bodies, paragraph)
        for a, z in _md_inline_code_spans(text):
            for i, s, e in _locate(paragraph, heads, a, z):
                out.setdefault(i, []).append((s, e))
                code.append((i, s, e))
        if len(paragraph) > 1:   # 行をまたぐリンクとタグ
            for spans, fixable in (
                    ([m.span(m.lastindex)
                      for m in _MD_NEXT_LINE_LINK_RE.finditer(text)], True),
                    (_html_attr_spans(text, True), False)):
                for a, z in spans:
                    for i, s, e in _locate(paragraph, heads, a, z):
                        add_links(i, [(s, e)], out.setdefault(i, []), fixable)
        paragraph.clear()

    def add_links(i, spans, ranges, fixable):
        for s, e in spans:
            target = bodies[i][s:e]
            if _MD_ANCHOR_RE.match(target):
                anchors.append((i, (s, e), fixable))
                continue
            path, mark, _anchor = target.partition("#")
            path = urllib.parse.unquote(path.strip("<\\\"'"))
            if mark and name and path in (name, "./" + name):
                at = s + target.index("#")
                anchors.append((i, (at, e), fixable))
                e = at
            ranges.append((s, e))

    for i, b in enumerate(bodies):
        ranges = _url_spans(b, ext == ".csv")
        if i < front:
            key = _MD_FRONT_KEY_RE.match(b)
            front_list = bool(key) or (front_list and b.lstrip().startswith("-"))
            if front_list:
                ranges.append((key.end() if key else 0, len(b)))
            out[i] = (ranges + _md_inline_code_spans(b)
                      + [m.span(1) for m in _MD_LINK_RE.finditer(b)]
                      + [m.span(1) for m in _HTML_ATTR_RE.finditer(b)])
            continue
        if is_md:
            state = _md_fence_state(b, fence) if fence else "outside"
            if state == "outside":
                fence = _md_open_fence(b)
            elif state == "close":
                fence = None
            if fence or state == "close":
                end_paragraph()
                out[i] = ranges + [(0, len(b))]
                code.append((i, 0, len(b)))
                continue
            md_rows.append((i, 0, len(b)))
            start = _MD_QUOTES_RE.match(b).end()
            depth = b.count(">", 0, start)
            rest = b[start:]
            heading = _MD_HEADING_RE.match(rest)
            if (paragraph and depth == para_depth
                    and _MD_UNDERLINE_RE.fullmatch(rest)):
                headings.append(([k for k, _s, _e in paragraph],
                                 [bodies[k][s:e].strip() for k, s, e in paragraph]))
                end_paragraph()
            else:
                if (not rest.strip() or _MD_BLOCK_RE.match(rest)
                        or depth > para_depth):
                    end_paragraph()
                if rest.strip():
                    if not paragraph:
                        para_depth = depth
                    paragraph.append((i, start, len(b)))
            if heading:
                headings.append(([i], [re.sub(r"[ \t]+#+[ \t]*$", "",
                                              heading.group(1))]))
                end_paragraph()
            links = [m.span(1) for m in _MD_LINK_RE.finditer(b)]
            m = _MD_REFDEF_RE.match(b)
            add_links(i, links + ([m.span(1)] if m else []), ranges, True)
            add_links(i, [m.span(1) for m in _HTML_ATTR_RE.finditer(b)]
                      + _html_attr_spans(b), ranges, False)
            ranges += [m.span(1) for m in _MD_WIKI_LINK_RE.finditer(b)]
            ranges += [m.span(m.lastindex) for m in _MD_SHORTCODE_RE.finditer(b)]
        elif is_html:
            ranges += [m.span(1) for m in _HTML_ATTR_RE.finditer(b)]
        elif ext in (".json", ".arb"):
            ranges += _json_key_spans(b)
        elif file_ref_re:
            ranges += [m.span(m.lastindex) for m in file_ref_re.finditer(b)]
            if i in toctree:
                ranges.append((0, len(b)))
        if ranges:
            out.setdefault(i, []).extend(ranges)
    end_paragraph()
    if anchors:
        _md_anchor_spans(bodies, headings, anchors, out)
    if ext == ".json":
        for i, s, e in _json_reference_spans(bodies):
            out.setdefault(i, []).append((s, e))
    if is_md or is_html:
        # CSS と JavaScript は、保護している id や class を参照する。HTML では、
        # タグが行をまたぐことがある
        unit = md_rows if is_md else [(i, 0, len(b)) for i, b in enumerate(bodies)]
        text, heads = _join_unit(bodies, unit)
        if is_md:
            found = _closed_ranges(text, _MD_HTML_CODE_RE, "</%s")
        else:
            found = [m.span(2) for m in _HTML_CODE_RE.finditer(text)]
            found += _html_attr_spans(text)
        for a, z in found:
            for i, s, e in _locate(unit, heads, a, z):
                out.setdefault(i, []).append((s, e))
    if is_html or ext in _DOC_CODE_RES:
        for i, s, e in _doc_code_spans(bodies, ext):
            out.setdefault(i, []).append((s, e))
    return out


def subtract_ranges(spans, ranges):
    """spans から ranges と重なる部分を取り除いた [(start, end)] を返す。

    1行に多数の範囲があっても線形に保つため、重なる範囲だけを二分探索で選ぶ。
    """
    merged = []
    for rs, rend in sorted(ranges):
        if merged and rs <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], rend)
        else:
            merged.append([rs, rend])
    ends = [r[1] for r in merged]
    out = []
    for s, e in spans:
        cur = s
        for k in range(bisect.bisect_right(ends, s), len(merged)):
            rs, rend = merged[k]
            if rs >= e:
                break
            if rs > cur:
                out.append((cur, rs))
            cur = rend
        if cur < e:
            out.append((cur, e))
    return out


def _brace_placeholders(text):
    """訳文の {name} や {{name}} の範囲を返す。

    ICU 形式の {n, plural, other {# 件}} では、変数名・型・分岐の条件だけを返し、
    分岐の中の訳文は含めない。括弧の対応が崩れていれば、単純な {…} だけを返す。
    """
    out = []
    stack = []        # "arg"=変数の指定、"text"=分岐の中の訳文、"literal"=ただの括弧
    start = 0         # 最も内側の "arg" のうち、まだ out に入れていない部分の開始
    unclosed = set()  # 以降に終わりがないと分かった {{ と {{{
    pos = 0
    m = _BRACE_RE.search(text)
    while m:
        i = m.start()
        pos = i + 1
        if text[i] == "}":
            closed = stack.pop() if stack else None
            if closed == "arg":
                out.append((start, pos))
            elif closed == "text":
                start = i
        elif stack and stack[-1] == "arg":
            out.append((start, i))
            stack.append("text")
        else:
            width = 3 if text.startswith("{{{", i) else 2
            end = -1
            if text.startswith("{{", i) and width not in unclosed:
                end = text.find("}" * width, i + width)
                if end == -1:
                    unclosed.add(width)
            if end != -1:
                pos = end + width
                out.append((i, pos))
            else:
                # 引用符を含むなら、文字列に埋め込まれた JSON などの括弧とみなす
                m = _BRACE_RE.search(text, pos)
                head = text[pos:m.start() if m else len(text)]
                stack.append("literal" if '"' in head else "arg")
                start = i
        m = _BRACE_RE.search(text, pos)
    if stack:
        return [m.span() for m in _SIMPLE_PLACEHOLDER_RE.finditer(text)]
    return out


def _join_unit(bodies, unit):
    """範囲 [(行index, start, end)] を改行でつなぎ、(文字列, 各範囲の先頭) を返す。"""
    text = "\n".join(bodies[i][s:e] for i, s, e in unit)
    heads = []
    total = 0
    for _i, s, e in unit:
        heads.append(total)
        total += e - s + 1
    return text, heads


def _locate(unit, heads, start, end):
    """_join_unit でつないだ文字列の範囲を、元の (行index, start, end) に戻す。"""
    for k in range(max(bisect.bisect_right(heads, start) - 1, 0), len(unit)):
        if heads[k] >= end:
            break
        i, s, e = unit[k]
        left = max(start - heads[k], 0) + s
        right = min(end - heads[k] + s, e)
        if left < right:
            yield i, left, right


def _translation_units(bodies, spans_by_line, ext, flow_rows):
    """訳文1つごとに、その範囲 [(行index, start, end)] を列挙する。"""
    if ext == ".strings":   # 値は行をまたげる
        unit = [(i, 0, len(b)) for i, b in enumerate(bodies)]
        text, heads = _join_unit(bodies, unit)
        for m in _STRINGS_ITEM_RE.finditer(text):
            if m.group(2):
                end = m.end(2) - (1 if m.group(3) else 0)
                yield list(_locate(unit, heads, m.start(2) + 1, end))
        return
    if ext in (".json", ".arb"):
        flow_rows = range(len(bodies))
    unit = []
    for i, b in enumerate(bodies):
        if i in flow_rows:
            # 引用符の外の括弧は、訳文ではなくデータの構造
            for m in _QUOTED_VALUE_RE.finditer(b):
                closed = len(m.group()) > 1 and m.group()[-1] == m.group()[0]
                yield [(i, m.start() + 1, m.end() - closed)]
            continue
        spans = spans_by_line.get(i, ())
        if b.strip() and not spans:
            if unit:
                yield unit
            unit = []
        for s, e in spans:
            if unit and b[:s].strip():   # キーや開始タグがあれば、新しい訳文
                yield unit
                unit = []
            if ext in (".po", ".pot") and b.startswith('"', s):
                s, e = s + 1, max(s + 1, b.rfind('"'))
            unit.append((i, s, e))
    if unit:
        yield unit


def placeholder_spans(bodies, spans_by_line, ext, flow_rows=()):
    """訳文の中の変数名やタグの属性の領域を {行index: [(start, end)]} で返す。

    書き換えるとプログラムが渡す名前や原文の ID と一致しなくなるため、検出のみ
    行い修正しない。変数やタグは行をまたぐことがあるので、訳文ごとに判定する。
    """
    out = {}
    for unit in _translation_units(bodies, spans_by_line, ext, flow_rows):
        text, heads = _join_unit(bodies, unit)
        ranges = ([m.span(1) for m in _HTML_ATTR_RE.finditer(text)]
                  + _html_attr_spans(text))
        if ext == ".ftl":
            ranges += [m.span() for m in _FTL_PLACEHOLDER_RE.finditer(text)]
        else:
            ranges += _brace_placeholders(text)
            ranges += [m.span() for m in _PERCENT_PLACEHOLDER_RE.finditer(text)]
        if ext in (".xliff", ".xlf"):
            ranges += [m.span() for m in _XLIFF_TAG_RE.finditer(text)]
        if not ranges:
            continue
        for a, z in ranges:
            for i, left, right in _locate(unit, heads, a, z):
                out.setdefault(i, []).append((left, right))
    return out


def _xml_value_spans(bodies, tag):
    # 属性部分は次の「<」を越えない(「>」のない長い行で2乗時間にしない)
    open_re = re.compile(r"<%s(?:\s[^<>]*)?(?:(?<!/)>|$)" % tag)
    rest_re = re.compile(r"[^<>]*(?:>|$)")
    close_re = re.compile(r"</%s>" % tag)
    spans = {}
    inside = False
    in_tag = False   # 開始タグの属性が次の行へ続いている
    for i, b in enumerate(bodies):
        pos = 0
        while pos <= len(b):
            if inside:
                close = close_re.search(b, pos)
                end = close.start() if close else len(b)
                if end > pos:
                    spans.setdefault(i, []).append((pos, end))
                if not close:
                    break
                inside = False
                pos = close.end()
                continue
            m = (rest_re.match(b, pos) if in_tag else open_re.search(b, pos))
            if not m:
                if not in_tag:
                    break
                in_tag = False   # 「>」の前に「<」がある壊れたタグ
                continue
            pos = m.end()
            if b[pos - 1:pos] == ">" and m.group():
                in_tag = False
                inside = b[pos - 2:pos] != "/>"
            else:
                in_tag = True
                break
    return spans


def _resx_data_rows(bodies):
    """.resx の、文字列ではない値の範囲を {行index: [(start, end)]} で返す。"""
    unit = [(i, 0, len(b)) for i, b in enumerate(bodies)]
    text, heads = _join_unit(bodies, unit)
    out = {}
    m = _RESX_DATA_RE.search(text)
    while m and not m.group().endswith("/>"):
        end = text.find("</" + m.group(1), m.end())
        if end == -1:
            break
        for i, s, e in _locate(unit, heads, m.end(), end):
            out.setdefault(i, []).append((s, e))
        m = _RESX_DATA_RE.search(text, end)
    return out


def _zh_flow_ranges(text):
    """JSON や YAML のフロー形式で、「zh」などのキーに対応する値の範囲を返す。"""
    out = []
    depth = 0
    start = None   # 値の開始位置と、そのときの括弧の深さ
    for m in _FLOW_TOKEN_RE.finditer(text):
        c = text[m.start()]
        if m.group(1):
            if (start is None and m.group(2)
                    and _ZH_TAG_RE.fullmatch(m.group(1).strip("\"'"))):
                start = (m.end(), depth)
        elif c in "[{":
            depth += 1
        else:
            if start and depth == start[1]:
                out.append((start[0], m.start()))
                start = None
            if c in "]}":
                depth -= 1
    if start:
        out.append((start[0], len(text)))
    return out


def _zh_html_ranges(text, need_close):
    """lang="zh" などの要素の中の範囲を返す。中の lang="ja" の要素は含めない。

    need_close なら、閉じていない要素は対象にしない(Markdown の本文でタグに
    触れただけのものを除く)。
    """
    out = []
    stack = []     # [要素名, 中国語か]
    counts = {}    # 要素名 → stack にある数
    start = None

    def pop_to(depth, at):
        nonlocal start
        while len(stack) > depth:
            top, zh = stack.pop()
            counts[top] -= 1
            if zh != (stack[-1][1] if stack else False):
                if zh:
                    out.append((start, at))
                else:
                    start = at

    for m in _XML_TAG_RE.finditer(text):
        if not m.group(3):
            continue
        name = m.group(3).lower()
        if m.group(2):
            if counts.get(name):
                depth = len(stack) - 1
                while stack[depth][0] != name:
                    depth -= 1
                pop_to(depth, m.start())
            continue
        if name in _HTML_CLOSING_TAGS:
            found = None
            for k in range(len(stack) - 1, max(-1, len(stack) - _HTML_SCOPE_MAX), -1):
                if stack[k][0] in _HTML_SCOPE_TAGS:
                    break
                if name in _HTML_OPTIONAL_END.get(stack[k][0], ()):
                    found = k
            if found is not None:
                pop_to(found, m.start())
        if name in _HTML_VOID_TAGS or (need_close and m.group(4).endswith("/")):
            continue
        outer = stack[-1][1] if stack else False
        lang = _LANG_ATTR_RE.search(m.group(4))
        zh = bool(_ZH_TAG_RE.fullmatch(lang.group(1))) if lang else outer
        stack.append((name, zh))
        counts[name] = counts.get(name, 0) + 1
        if zh and not outer:
            start = m.end()
        elif outer and not zh:
            out.append((start, m.start()))
    if stack and stack[-1][1] and not need_close:
        out.append((start, len(text)))
    return out


def _zh_xliff_ranges(text):
    """XLIFF で、中国語と宣言された <target> の中の範囲を返す。"""
    out = []
    covered = 0
    default = current = False
    for m in _XML_TAG_RE.finditer(text):
        name = (m.group(3) or "").lower().rpartition(":")[2]
        if m.group(2) or name not in ("xliff", "file", "target"):
            continue
        lang = (_LANG_ATTR_RE if name == "target" else _XLIFF_LANG_RE).search(m.group(4))
        zh = bool(_ZH_TAG_RE.fullmatch(lang.group(1))) if lang else None
        if name == "xliff":
            default = current = bool(zh)
        elif name == "file":
            current = default if zh is None else zh
        elif ((current if zh is None else zh) and m.start() >= covered
              and not m.group(4).endswith("/")):
            end = text.find("</" + m.group(3), m.end())
            covered = end if end != -1 else len(text)
            out.append((m.end(), covered))
    return out


def _blank_ranges(line, ranges):
    """line の ranges の部分を空白に置き換える。長さは変えない。"""
    parts = []
    pos = 0
    for s, e in sorted(ranges):
        if e > pos:
            s = max(s, pos)
            parts += (line[pos:s], " " * (e - s))
            pos = e
    return "".join(parts) + line[pos:]


def _zh_yaml_rows(bodies):
    """YAML で「zh:」などのキーに対応する値の範囲を {行index: [(start, end)]} で返す。"""
    parts = yaml_parts(bodies)
    out = {}
    # 文字列やフロー形式の途中の行に、キーはない
    inside = set(parts.blocks)
    inside.update(i for i, (s, _e) in parts.quoted.items()
                  if s == 0 and i - 1 in parts.quoted)
    for (row, col), (last, end) in parts.flows:
        inside.update(range(row + 1, last + 1))
        unit = [(i, col if i == row else 0, end if i == last else len(bodies[i]))
                for i in range(row, last + 1)]
        text, heads = _join_unit(bodies, unit)
        for a, z in _zh_flow_ranges(text):
            for i, s, e in _locate(unit, heads, a, z):
                out.setdefault(i, []).append((s, e))
    column = None   # 中国語のキーの桁
    for i, b in enumerate(bodies):
        st = b.lstrip()
        if st and i not in inside:
            width = len(b) - len(st)
            if column is not None and not st.startswith("#") and not (
                    width > column or (width == column and st.startswith("- "))
                    or (width == column and st == "-")):
                column = None
            if column is None:
                start = _YAML_MARKS_RE.match(b).end()
                if _YAML_ZH_RE.match(b, start):
                    column = start
        if column is not None:
            out[i] = [(0, len(b))]
    return out


def declared_chinese_spans(bodies, ext, code=()):
    """ファイル自身が中国語と宣言している部分を {行index: [(start, end)]} で返す。

    1つのファイルに日本語と中国語が並んでいても、中国語の部分だけを対象外にする。
    code は Markdown のコードの範囲で、中に書かれたタグは読まない。
    """
    if ext in (".yml", ".yaml"):
        return _zh_yaml_rows(bodies)
    if code:
        blank = {}
        for i, s, e in code:
            blank.setdefault(i, []).append((s, e))
        bodies = list(bodies)
        for i, ranges in blank.items():
            bodies[i] = _blank_ranges(bodies[i], ranges)
    unit = [(i, 0, len(b)) for i, b in enumerate(bodies)]
    text, heads = _join_unit(bodies, unit)
    out = {}
    ranges = []
    if ext in (".po", ".pot"):
        entries = [m.start() for m in _PO_ENTRY_RE.finditer(text)]
        header = text[:entries[1] if len(entries) > 1 else len(text)]
        if _PO_ZH_RE.search(header):
            ranges = [(0, len(text))]
    elif ext == ".arb":
        if _ARB_ZH_RE.search(text):
            ranges = [(0, len(text))]
    elif ext == ".json":
        ranges = _zh_flow_ranges(text)
    elif ext in (".xliff", ".xlf"):
        ranges = _zh_xliff_ranges(text)
    elif ext == ".html":
        ranges = _zh_html_ranges(text, False)
    elif ext == ".md":
        ranges = _zh_html_ranges(text, True)
    for a, z in ranges:
        for i, s, e in _locate(unit, heads, a, z):
            out.setdefault(i, []).append((s, e))
    return out


def _strings_continued(bodies):
    """.strings の値が前の行から続く行を {行index: 続きが終わる桁} で返す。"""
    out = {}
    text = "\n".join(bodies)
    row = pos = 0
    for m in _STRINGS_ITEM_RE.finditer(text):
        if not m.group(1) or not m.group(3) or "\n" not in m.group(2):
            continue
        row += text.count("\n", pos, m.start(2))
        pos = m.start(2)
        last = row + m.group(2).count("\n")
        for i in range(row + 1, last):
            out[i] = len(bodies[i])
        out[last] = len(m.group(2)) - m.group(2).rindex("\n") - 1
    return out


def _strings_value_spans(line):
    """.strings の行の値の範囲を返す。1行に複数の組があってもキーを除く。"""
    m = _STRINGS_KEY_RE.match(line)
    if not m:
        return []
    keys = [x.span() for x in _STRINGS_TOKEN_RE.finditer(line, m.end())
            if x.group(1)]
    return subtract_ranges([(m.end(), len(line))], keys)


def _yaml_flow_keys(line, start, depth):
    """YAML のフロー形式にあるキーの範囲と、行末での括弧の深さを返す。"""
    keys = []
    expect = True   # 次の要素がキーになりうる位置か
    for m in _YAML_FLOW_RE.finditer(line, start):
        if m.group(3):
            depth += {"{": 1, "[": 1, "}": -1, "]": -1}.get(m.group(3), 0)
            expect = m.group(3) in "{[,"
            if depth <= 0:
                return keys, 0
        elif m.group(1):
            if m.group(2) and expect:
                keys.append(m.span(1))
            expect = False
        elif m.group().strip():
            k = _YAML_PLAIN_KEY_RE.match(m.group()) if expect else None
            if k:
                keys.append((m.start() + k.start(1), m.start() + k.end(1)))
            expect = False
    return keys, depth


def locale_value_spans(bodies, ext, flow_rows=None):
    """翻訳ファイルの「値」の領域を {行index: [(start, end)]} で返す。

    flow_rows に set を渡すと、YAML のフロー形式({…} や […])の行を加える。
    """
    if ext in _L10N_TAGS:
        spans = _xml_value_spans(bodies, _L10N_TAGS[ext])
        for i, ranges in (_resx_data_rows(bodies) if ext == ".resx" else {}).items():
            spans[i] = subtract_ranges(spans.get(i, []), ranges)
        return spans
    spans = {}

    def add(i, start):
        if start < len(bodies[i]):
            spans[i] = [(start, len(bodies[i]))]

    active = False   # .po の msgstr 継続行 / .properties の継続行
    in_key = False   # .properties のキーの途中で行が続いている
    depth = 0        # YAML のフロー形式の括弧の深さ
    blocks, quoted = (yaml_parts(bodies)[:2] if ext in (".yml", ".yaml")
                      else ((), {}))
    continued = _strings_continued(bodies) if ext == ".strings" else {}
    key_column = None   # YAML の「? キー」の「?」の桁。次の行へ続くことがある
    for i, b in enumerate(bodies):
        st = b.lstrip()
        indent = len(b) - len(st)
        if key_column is not None and (not st or indent > key_column):
            continue
        key_column = None
        if (ext in (".yml", ".yaml") and not depth and i not in blocks
                and not (i in quoted and quoted[i][0] == 0)):
            m = _YAML_EXPLICIT_KEY_RE.match(b)
            if m:
                key_column = m.end() - 1
                continue
        if not st:
            active = False
        elif ext in (".po", ".pot"):
            if st.startswith("msgstr"):
                active = True
                if '"' in b:
                    add(i, b.index('"'))
            elif st.startswith('"') and active:
                add(i, indent)
            else:
                active = False
        elif ext == ".properties":
            if active and not in_key:
                add(i, indent)
            elif active or st[0] not in "#!":
                m = _PROPERTIES_KEY_RE.match(b)
                # 区切りの前に行末の「\\」が来たら、次の行もキーの続き
                in_key = not m.group(1) and b[m.end():] == "\\"
                if not in_key:
                    add(i, m.end())
            # 行末の「\\」が偶数個なら、値の一部であり継続行ではない
            slashes = len(b) - len(b.rstrip("\\"))
            active = (active or st[0] not in "#!") and slashes % 2 == 1
        elif i in continued:
            keys = [x.span() for x in _STRINGS_TOKEN_RE.finditer(b, continued[i])
                    if x.group(1)]
            spans[i] = subtract_ranges([(0, len(b))], keys)
        elif i in blocks or (i in quoted and i - 1 in quoted
                             and quoted[i][0] == 0):
            add(i, indent)   # 前の行から続く文字列
        elif ext in (".strings", ".arb"):
            values = (_strings_value_spans(b) if ext == ".strings" else
                      subtract_ranges([(0, len(b))], _json_key_spans(b)))
            if values:
                spans[i] = values
        elif ext == ".ftl":
            if st.startswith("#"):
                continue
            if indent:
                m = _FTL_ATTR_RE.match(b)
                add(i, m.end() if m else indent)
            else:
                m = _FTL_KEY_RE.match(b)
                if m:
                    add(i, m.end())
        else:   # .yml / .yaml(コメント行と継続行は行全体を対象にする)
            m = _YAML_KEY_RE.match(b)
            if depth and not indent and m:
                depth = 0   # 字下げのないキーは、フロー形式の外にある
            m = None if depth else _YAML_FLOW_START_RE.match(b) or m
            start = m.end() if m else indent
            value = b[start:].lstrip()
            if depth or value.startswith(("{", "[")):
                keys, depth = _yaml_flow_keys(b, start, depth)
                if flow_rows is not None:
                    flow_rows.add(i)
                spans[i] = subtract_ranges([(start, len(b))], keys)
            else:
                add(i, start)
    return spans


# ---------------------------------------------------------------------------
# 3. スキャン本体
# ---------------------------------------------------------------------------

class Finding(object):
    def __init__(self, line_no, col, kind, src, dst, context):
        self.line_no = line_no      # 1始まり
        self.col = col              # 1始まり(行内の文字位置)
        self.kind = kind            # fix / ambiguous / suspicious / punct
        self.src = src
        self.dst = dst              # str か list か None
        self.context = context

    def to_dict(self):
        return {"line": self.line_no, "col": self.col, "kind": self.kind,
                "src": self.src, "dst": self.dst, "context": self.context}


# 走査結果1ファイル分。fatal は終了コード(2=エラー)に影響するエラーかどうか。
# (意図的な中国語文書の除外 SkipFile は fatal ではない)
Result = namedtuple("Result",
                    ["path", "findings", "old", "new", "err", "enc", "fatal"])


@functools.lru_cache(maxsize=None)
def is_simplified_only(ch):
    """中国本土の簡体字にしかない字か。

    GB2312 に収録され、日本語(JIS X 0208/0213)にも台湾(Big5)にも無い字だけを
    対象にする。Shift-JIS で表せないことだけを根拠にすると、森鷗外の「鷗」や
    草彅剛の「彅」のような実在の表記を誤検出する。台湾で使う字も日本語と共通する
    ものが多いため、簡体字であるという積極的な根拠がある字に限定する。
    """
    return (_encodable(ch, "gb2312")
            and not _in_japanese_charset(ch)
            and not _in_taiwan_charset(ch))


def _word_at(text, idx, words):
    """text[idx] の字を含む形で words のいずれかが出現しているか。"""
    ch = text[idx]
    for word in words:
        offset = word.find(ch)
        while offset != -1:
            if idx >= offset and text.startswith(word, idx - offset):
                return True
            offset = word.find(ch, offset + 1)
    return False


def is_ambiguous_use(text, idx):
    """AMBIGUOUS の字を、この文脈で「要確認」として報告すべきか。"""
    ch = text[idx]
    if _word_at(text, idx, _JAPANESE_WORDS.get(ch, ())):
        return False
    words = _CHINESE_WORDS.get(ch)
    return words is None or _word_at(text, idx, words)


def is_suspicious_use(text, idx):
    """SUSPICIOUS の字を報告すべきか。喇嘛 のような日本語の語では報告しない。"""
    return not _word_at(text, idx, _JAPANESE_WORDS.get(text[idx], ()))


def scan_text(text, fix_punct=False):
    """1テキスト断片中の検出結果 [(位置, 種別, 原字, 候補)] を返す。"""
    out = []
    for idx, ch in enumerate(text):
        if ch in MAP:
            out.append((idx, "fix", ch, MAP[ch]))
        elif ch in AMBIGUOUS:
            if is_ambiguous_use(text, idx):
                out.append((idx, "ambiguous", ch, AMBIGUOUS[ch]))
        elif ch in SUSPICIOUS:
            if is_suspicious_use(text, idx):
                out.append((idx, "suspicious", ch, None))
        elif "一" <= ch <= "鿿" and is_simplified_only(ch):
            out.append((idx, "suspicious", ch, None))
        elif fix_punct and ch in PUNCT:
            out.append((idx, "punct", ch, PUNCT[ch]))
    return out


def _has_ignored(src, ignore):
    """検出した文字列 src が --ignore-chars の字を含むか。

    報告と修正の対象をそろえるため、scan と fix_region の両方で使う。
    """
    return any(ch in ignore for ch in src)


def _word_positions(text, word, right):
    """誤字 word の位置を列挙する。すでに正字 right の一部である箇所と、
    _TYPO_EXCEPTIONS に当たる箇所は除く。

    「ユーザ→ユーザー」の辞書で、正しい「ユーザー」を「ユーザーー」にしないため。
    """
    offsets = [k for k in range(len(right)) if right.startswith(word, k)]
    valid = _TYPO_EXCEPTIONS.get(word)
    i = text.find(word)
    while i != -1:
        if (any(i >= k and text.startswith(right, i - k) for k in offsets)
                or (valid and valid.match(text, i))):
            i = text.find(word, i + 1)
        else:
            yield i
            i = text.find(word, i + len(word))


def _replace_word(text, word, right):
    parts = []
    pos = 0
    for i in _word_positions(text, word, right):
        parts += (text[pos:i], right)
        pos = i + len(word)
    return "".join(parts) + text[pos:]


def fix_region(text, args):
    """確実な修正を適用する(文字マップ/句読点/重複記号/誤字辞書/全角半角)。"""
    t = text
    ignore = getattr(args, "ignore_chars", None) or ()
    if args.fix_words and not args.no_typos:
        # --no-typos では語の検出を行わないため、無報告の書き換えもしない
        for w in sorted(TYPO_WORDS, key=len, reverse=True):
            if not _has_ignored(w, ignore):
                t = _replace_word(t, w, TYPO_WORDS[w])
    res = []
    for ch in t:
        if ch in ignore:
            res.append(ch)
        elif ch in MAP:
            res.append(MAP[ch])
        elif args.punct and ch in PUNCT:
            res.append(PUNCT[ch])
        else:
            res.append(ch)
    t = "".join(res)
    if not args.no_typos:
        # --no-typos は検出だけでなく修正も無効化する(無報告の書き換え防止)
        for pattern, rep in _DUP_PUNCT:
            t = pattern.sub(lambda m, rep=rep: m.group()
                            if _has_ignored(m.group(), ignore) else rep, t)
    if args.width:
        t = normalize_width(t, ignore)
    return t


def apply_spans(body, spans, args):
    """行内のコメント領域 (s, e) に fix_region を適用した行を返す。

    修正が文字数を変える(重複句読点の除去・半角カナの濁点結合・語置換)と、
    後続スパンのオフセットがずれて無関係な位置の文字が壊れる。そのため
    位置は常に修正前の行から取り、結果は最後に1回だけ連結する(スパンの多い
    1行の JSON でも線形に保つ)。spans は昇順で重ならないこと。
    """
    parts = []
    pos = 0
    for s, e in spans:
        parts.append(body[pos:s])
        parts.append(fix_region(body[s:e], args))
        pos = e
    parts.append(body[pos:])
    return "".join(parts)


def normalize_width(text, ignore=()):
    """全角英数字→半角、半角カナ→全角カナ(濁点結合込み)。scan_width の候補に従う。"""
    parts = []
    pos = 0
    for i, _kind, src, dst in scan_width(text):
        if not _has_ignored(src, ignore):
            parts.append(text[pos:i])
            parts.append(dst)
            pos = i + len(src)
    parts.append(text[pos:])
    return "".join(parts)


def scan_words(text):
    """誤字辞書に一致する語の [(位置, 種別, 語, 候補)] を返す。"""
    out = []
    for w, r in TYPO_WORDS.items():
        out += [(i, "word", w, r) for i in _word_positions(text, w, r)]
    out.sort()
    return out


def scan_dup_particles(text):
    return [(mt.start(), "particle", mt.group(0), None)
            for mt in _PARTICLE_DUP_RE.finditer(text)]


def scan_dup_punct(text):
    """重複句読点の報告(修正自体は fix_region が行う)。"""
    out = []
    for pattern, rep in _DUP_PUNCT:
        for mt in pattern.finditer(text):
            out.append((mt.start(), "dup", mt.group(0), rep))
    out.sort()
    return out


def scan_width(text):
    """全角英数字・半角カナの報告(normalize_width も、この結果に従って修正する)。

    濁点・半濁点は直前のカナと結合した1件(例: ｶﾞ→ガ)として扱う。
    """
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in _HWKANA and i + 1 < n:
            nxt = text[i + 1]
            if nxt == "ﾞ" and ch in _VOICED:
                out.append((i, "width", ch + nxt, _VOICED[ch]))
                i += 2
                continue
            if nxt == "ﾟ" and ch in _HANDAKU:
                out.append((i, "width", ch + nxt, _HANDAKU[ch]))
                i += 2
                continue
        o = ord(ch)
        if (0xFF10 <= o <= 0xFF19 or 0xFF21 <= o <= 0xFF3A
                or 0xFF41 <= o <= 0xFF5A):
            out.append((i, "width", ch, chr(o - 0xFEE0)))
        elif ch in _HWKANA:
            out.append((i, "width", ch, _HWKANA[ch]))
        i += 1
    return out


def _printable(text):
    """端末の表示を操作されないよう、制御文字を \\x1b のような表記にする。"""
    return _CONTROL_RE.sub(lambda m: "\\x%02x" % ord(m.group()), str(text))


def context_of(line, col0, width=26):
    """検出位置の前後を略して表示する。col0 は 0始まり。"""
    s = max(0, col0 - 8)
    e = min(len(line), col0 + width)
    frag = line[s:e]
    if s > 0:
        frag = "…" + frag
    if e < len(line):
        frag = frag + "…"
    return frag.replace("\t", " ")


def bom_encoding(raw):
    """UTF-16/32 の BOM があれば (バイト順付きコーデック, BOM) を返す。"""
    # UTF-32LE の BOM は UTF-16LE の BOM で始まるため、先に調べる
    for codec, bom in (("utf-32-le", codecs.BOM_UTF32_LE),
                       ("utf-32-be", codecs.BOM_UTF32_BE),
                       ("utf-16-le", codecs.BOM_UTF16_LE),
                       ("utf-16-be", codecs.BOM_UTF16_BE)):
        if raw.startswith(bom):
            return codec, bom
    return None


def _is_utf8_text(raw):
    """NUL を含まない UTF-8 か。英数字や改行のある UTF-16/32 は NUL を含む。"""
    try:
        return "\x00" not in raw.decode("utf-8")
    except UnicodeDecodeError:
        return False


def wide_encoding(raw, encoding):
    """UTF-16/32 指定時に (バイト順付きコーデック, BOM) を返す。他は None。

    書き戻しでバイト順と BOM の有無が変わらないよう、読み込み時に確定する。
    """
    name = codecs.lookup(encoding).name
    boms = {"utf-16": (codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE),
            "utf-32": (codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)}
    if name in boms:
        le, be = boms[name]
        if raw.startswith(le):
            return name + "-le", le
        if raw.startswith(be):
            return name + "-be", be
        return name + ("-le" if sys.byteorder == "little" else "-be"), b""
    if name[:-3] in boms and name[-3:] in ("-le", "-be"):
        bom = boms[name[:-3]][0 if name.endswith("-le") else 1]
        return name, bom if raw.startswith(bom) else b""
    return None


def encode_text(text, encoding):
    """テキストを書き戻し用のバイト列にする(wide_encoding の結果にも対応)。"""
    if isinstance(encoding, tuple):
        codec, bom = encoding
        return bom + text.encode(codec)
    return text.encode(encoding)


def _encode_changed_line(text, raw, encoding):
    """raw の行を直した text を符号化する。直していない字は元のバイト列にする。"""
    decoder = codecs.getincrementaldecoder(encoding)()
    originals = {}   # 字 → 元のバイト列(出現順)
    pending = b""
    for k in range(len(raw)):
        pending += raw[k:k + 1]
        ch = decoder.decode(raw[k:k + 1])
        if ch:
            originals.setdefault(ch, []).append(pending)
            pending = b""
    # 修正で増減していない字なら、k 番目の字は元の k 番目の字に対応する
    keep = {ch: iter(seqs) for ch, seqs in originals.items()
            if len(ch) == 1 and text.count(ch) == len(seqs)
            and any(seq != ch.encode(encoding) for seq in seqs)}
    if not keep:
        return text.encode(encoding)
    parts = []
    for piece in re.split("([%s])" % re.escape("".join(keep)), text):
        parts.append(next(keep[piece]) if piece in keep
                     else piece.encode(encoding))
    return b"".join(parts)


def encode_like(text, encoding, raw):
    """raw を読んで直した text を、書き戻し用のバイト列にする。

    cp932 の「∵」や「髙」のように符号を2つ持つ字は、符号化し直すだけで元と違う
    バイト列になりうる。修正と関係のない差分を出さないよう、元の符号を保つ。
    """
    data = encode_text(text, encoding)
    if isinstance(encoding, tuple):
        return data
    try:
        if raw.decode(encoding).encode(encoding) == raw:
            return data
        old = _RAW_LINE_RE.findall(raw)
        new = _LINE_RE.findall(text)
        if len(old) != len(new):
            return data
        same = b"".join(
            o if o.decode(encoding) == t else _encode_changed_line(t, o, encoding)
            for o, t in zip(old, new))
        return same if same.decode(encoding) == text else data
    except UnicodeError:
        return data


class FileScanner(object):
    def __init__(self, args):
        self.args = args

    def read(self, path):
        """(テキスト, 書き戻し用エンコーディング) を返す。

        BOM 付き UTF-8 の場合は utf-8-sig で読み書きし、BOM を保持する。
        UTF-16/32 はバイト順と BOM の有無を保持する。
        """
        limit = self.args.max_size * 1024 * 1024   # 0 は上限なし
        with open(path, "rb") as f:
            raw = f.read(limit + 1) if limit else f.read()
        # BOM は --encoding より優先する。.strings の UTF-16 と UTF-8 が混在しても
        # 走査でき、--encoding utf-16 で UTF-8 のファイルを壊さない
        wide = bom_encoding(raw)
        if not wide and not raw.startswith(codecs.BOM_UTF8):
            wide = wide_encoding(raw, self.args.encoding)
        utf8 = (wide is not None and not wide[1]
                and not (limit and len(raw) > limit) and _is_utf8_text(raw))
        if utf8:
            wide = None
        # --all が拾った大きなバイナリをサイズ超過のエラーにしないよう、先に判定する
        if not wide and b"\x00" in raw:
            raise BinaryFile("バイナリファイルの可能性")
        if limit and len(raw) > limit:
            raise IOError("ファイルが大きすぎます (>%dMB。--max-size で変更できます)"
                          % self.args.max_size)
        if wide:
            # UTF-16/32 は正常なテキストにも NUL バイトが含まれるため、
            # デコード後の文字で判定する
            text = raw[len(wide[1]):].decode(wide[0])
            if "\x00" in text:
                raise BinaryFile("バイナリファイルの可能性")
            return text, wide
        if raw.startswith(codecs.BOM_UTF8):
            enc = "utf-8-sig"
        elif utf8:
            enc = "utf-8"
        elif codecs.lookup(self.args.encoding).name == "utf-8-sig":
            enc = "utf-8"   # BOM の無いファイルに BOM を付け足さない
        else:
            enc = self.args.encoding
        return raw.decode(enc), enc

    def classify(self, path):
        _, ext = os.path.splitext(path)
        ext = ext.lower()
        if self.args.l10n and ext in LOCALE_EXTS:
            return "locale", ext
        if ext in DOC_EXTS:
            return "doc", None
        lang = EXT_LANG.get(ext)
        if lang:
            return "code", lang
        same_as = BASENAME_EXT.get(os.path.basename(path))
        if same_as:
            return "code", EXT_LANG[same_as]
        return None, None

    def _check_chinese_path(self, path):
        """名前が中国語を示すファイルを対象外にする。

        GBK などで書かれたファイルをデコードエラーにしないよう、読む前に呼ぶ。
        """
        if self.args.no_skip_zh:
            return
        if ZH_NAME_RE.search(os.path.basename(path)):
            raise SkipFile("ファイル名が中国語(zh/cn)を示すため除外")
        parent = os.path.dirname(path)
        named = os.path.normpath(parent).split(os.sep)
        actual = os.path.abspath(parent)
        # ホームディレクトリより上は、「zh」という利用者名などと紛れるため見ない
        home = os.path.join(os.path.expanduser("~"), "")
        if (actual + os.sep).startswith(home):
            actual = actual[len(home):]
        if (any(ZH_LOCALE_RE.fullmatch(p) for p in actual.split(os.sep)[-3:])
                or (self.args.l10n
                    and any(ZH_DIR_RE.search(p) for p in named[-3:]))):
            raise SkipFile("ディレクトリ名が中国語ロケール(zh)を示すため除外")

    def _check_chinese_text(self, text, kind):
        """かなを含まず中国語系の字が多い文書を対象外にする。"""
        if self.args.no_skip_zh or kind not in ("doc", "locale"):
            return
        if _KANA_RE.search(text):
            return
        # 「机」や「澤」のように日本語でも使う字は、報告する文脈のときだけ数える。
        # 漢字だけの日本語の表(CSV や名簿)を中国語文書と誤認しないため
        hits = sum(1 for i, ch in enumerate(text)
                   if ch in MAP
                   or (ch in SUSPICIOUS and is_suspicious_use(text, i))
                   or (ch in AMBIGUOUS and is_ambiguous_use(text, i)))
        if hits >= 10:
            raise SkipFile("かなを含まず中国語系文字が多いため、"
                           "中国語文書と推定して除外")

    def scan(self, path, kind, lang):
        """戻り値: (findings, original_lines, fixed_lines, write_encoding)"""
        self._check_chinese_path(path)
        text, enc = self.read(path)
        # str.splitlines は改ページ(\x0c)や U+2028 でも分割し、エディタや Git と
        # 行番号がずれるため、改行文字だけで分ける
        lines = _LINE_RE.findall(text)
        bodies = [ln.rstrip("\r\n") for ln in lines]
        ext = os.path.splitext(path)[1].lower()
        doc_format = SAME_FORMAT.get(ext, ext)
        code = []
        protected = protected_spans(bodies, doc_format, os.path.basename(path), code)
        self._check_chinese_text(text, kind)
        ignore = self.args.ignore_chars
        # コメント領域はファイル全体を通じて一度に計算(ブロック継続のため)
        spans_by_line = {}
        flow_rows = set()
        if kind == "locale":
            spans_by_line = locale_value_spans(bodies, ext, flow_rows)
        elif kind == "doc":
            for i, b in enumerate(bodies):
                spans_by_line[i] = [(0, len(b))] if b else []
        elif not self.args.include_strings:
            lang_ext = BASENAME_EXT.get(os.path.basename(path), ext)
            lang = _file_lang(bodies, lang, lang_ext)
            masked = mask_strings(bodies, lang, lang_ext)
            syntax = SYNTAX.get(lang_ext, DEFAULT_SYNTAX)
            for i, s, e in iter_comment_spans(masked, lang, syntax):
                spans_by_line.setdefault(i, []).append((s, e))
        else:
            for i, b in enumerate(bodies):
                spans_by_line[i] = [(0, len(b))] if b else []

        if kind in ("locale", "doc") and not self.args.no_skip_zh:
            declared = declared_chinese_spans(bodies, doc_format, code)
            before = any(spans_by_line.values())
            for i, ranges in declared.items():
                if i in spans_by_line:
                    spans_by_line[i] = subtract_ranges(spans_by_line[i], ranges)
            if before and not any(spans_by_line.values()):
                raise SkipFile("ファイルが中国語(zh)と宣言しているため除外")

        if kind == "locale" or doc_format in (".json", ".arb"):
            for i, ranges in placeholder_spans(bodies, spans_by_line, doc_format,
                                               flow_rows).items():
                protected.setdefault(i, []).extend(ranges)

        findings = []
        fixed_lines = []
        for i, raw in enumerate(lines):
            body = bodies[i]
            eol = raw[len(body):]
            fixed = body
            spans = spans_by_line.get(i, [])
            for s, e in spans:
                seg = body[s:e]
                for col0, fkind, src, dst in scan_text(seg, self.args.punct):
                    if _has_ignored(src, ignore):
                        continue
                    findings.append(Finding(
                        i + 1, s + col0 + 1, fkind, src, dst,
                        context_of(body, s + col0)))
                extra = []
                if not self.args.no_typos:
                    extra += (scan_words(seg) + scan_dup_punct(seg)
                              + scan_dup_particles(seg))
                # --width の検出は --no-typos の対象外(修正側と対にするため)
                if self.args.width:
                    extra += scan_width(seg)
                for col0, fkind, src, dst in extra:
                    if _has_ignored(src, ignore):
                        continue
                    findings.append(Finding(
                        i + 1, s + col0 + 1, fkind, src, dst,
                        context_of(body, s + col0)))
            if self.args.fix or self.args.diff:
                fix_spans = subtract_ranges(spans, protected.get(i, []))
                fixed = apply_spans(body, fix_spans, self.args)
            fixed_lines.append(fixed + eol)

        # ドキュメント全体で括弧の対応を確認(コードでは誤検出が多いため対象外)
        if kind == "doc" and not self.args.no_typos:
            # 中国語と宣言した部分の括弧は数えない
            scanned = "".join(bodies[i][s:e] for i, spans in spans_by_line.items()
                              for s, e in spans)
            for opener, closer, label in (("「", "」", "かぎ括弧"),
                                          ("『", "』", "二重かぎ括弧"),
                                          ("（", "）", "全角丸括弧"),
                                          ("【", "】", "隅付き括弧")):
                if _has_ignored(opener + closer, ignore):
                    continue
                no = scanned.count(opener)
                nc = scanned.count(closer)
                if no != nc:
                    findings.append(Finding(
                        0, 0, "bracket", label, None,
                        "%s: %d個 / %s: %d個" % (opener, no, closer, nc)))
        return findings, lines, fixed_lines, enc


# ---------------------------------------------------------------------------
# 4. 出力・修正処理
# ---------------------------------------------------------------------------

KIND_LABEL = {
    "fix": "修正候補",
    "word": "誤字候補",
    "ambiguous": "要確認",
    "suspicious": "中華圏専用字",
    "dup": "重複記号",
    "particle": "助詞重複?",
    "bracket": "括弧不一致",
    "width": "全角/半角",
    "punct": "句読点",
}


def print_report(results):
    total = sum(len(r.findings) for r in results)
    shown = 0
    truncated = False
    for r in results:
        if r.err:
            print("スキップ: %s (%s)" % (_printable(r.path), _printable(r.err)))
            continue
        if not r.findings or truncated:
            continue
        print("=== %s (%d件)" % (_printable(r.path), len(r.findings)))
        for f in r.findings:
            if shown >= 400:
                print("  … (表示は400件で打ち切り。--json を利用してください)")
                truncated = True
                break
            if f.dst is None:
                sug = ("(削除/書き直しを検討)" if f.kind == "suspicious"
                       else "(自動修正なし・内容を確認)")
            elif isinstance(f.dst, list):
                sug = "/".join(f.dst)
            else:
                sug = f.dst
            print("  %5d:%-4d %-8s %s → %s   「%s」" % (
                f.line_no, f.col, KIND_LABEL[f.kind], _printable(f.src),
                _printable(sug), _printable(f.context)))
            shown += 1
    print("-" * 60)
    print("合計: %d件" % total)


def _dump_json(data, stream):
    """stream に書ける JSON 文字列を返す。

    cp932 などの出力先で表せない字は、そのままだと backslashreplace により
    \\xe9 のような JSON として無効な表記になるため、\\uXXXX 形式で出力する。
    """
    text = json.dumps(data, ensure_ascii=False, indent=2)
    try:
        text.encode(getattr(stream, "encoding", None) or "utf-8")
    except (UnicodeEncodeError, LookupError):
        text = json.dumps(data, indent=2)
    return text


def print_diff(path, old_lines, new_lines, stream=None):
    stream = stream or sys.stdout
    diff = difflib.unified_diff(old_lines, new_lines,
                                fromfile="a/" + _printable(path),
                                tofile="b/" + _printable(path))
    for line in diff:
        stream.write(line)
        if not line.endswith("\n"):
            # 末尾に改行のないファイルで、次の行と連結されないようにする
            stream.write("\n\\ No newline at end of file\n")


def _create_backup(path):
    """path の現在の内容を新しいバックアップに写し、そのパスを返す。

    既存のファイルは上書きしない。前回の --fix で残した元の内容を失わないよう、
    2つ目以降は a.md.1.bak-ja-kanji-lint のように番号を付ける。O_EXCL により、
    同名のシンボリックリンクがあってもリンク先へは書き込まない。
    """
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    for n in itertools.count():
        bak = path + (".%d" % n if n else "") + BACKUP_SUFFIX
        try:
            fd = os.open(bak, flags, 0o600)
        except FileExistsError:
            continue
        break
    try:
        with os.fdopen(fd, "wb") as dst, open(path, "rb") as src:
            shutil.copyfileobj(src, dst)
        shutil.copystat(path, bak)
    except BaseException:
        _unlink_quietly(bak)
        raise
    return bak


def _unlink_quietly(path):
    try:
        os.unlink(path)
    except OSError:
        pass


def _decode_like(raw, encoding):
    """raw を、FileScanner.read が返したエンコーディングで読む。"""
    if isinstance(encoding, tuple):
        codec, bom = encoding
        return raw[len(bom):].decode(codec) if raw.startswith(bom) else None
    return raw.decode(encoding)


def _overwrite_in_place(target, data, raw, tmp):
    """ハードリンクを保つため、target を同じファイルのまま data に書き換える。

    tmp は元の内容 raw の控え。失敗したら元の内容に戻し、それもできなければ
    控えを残して場所を知らせる。
    """
    with open(target, "r+b") as f:
        try:
            f.write(data)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
        except OSError as ex:
            try:
                f.seek(0)
                f.write(raw)
                f.truncate()
                f.flush()
            except OSError:
                raise _KeepCopy("元の内容を %s に残しました" % tmp) from ex
            raise


class _KeepCopy(OSError):
    """書き込みに失敗し、元の内容の控えを残す必要がある。"""


def apply_fix(path, old_lines, fixed_lines, do_backup, encoding, stream=None):
    """ファイルを修正後の内容で書き戻す。エンコーディング(BOM 含む)を保持する。

    書き込みは同一ディレクトリの一時ファイル経由で行い、書き込み失敗時
    にファイルが空になったり断片化しないようにする。シンボリックリンクが
    直接指定された場合は、実体ファイルを書き換える。ハードリンクのあるファイルは、
    リンクが切れないよう、控えを取ってから直接書き換える。走査の後に内容が変わって
    いたら、その変更を失わないよう書き込まずにエラーにする。
    """
    stream = stream or sys.stdout
    # バックアップや一時ファイルを作る前に符号化し、失敗時は何も変更しない
    with open(path, "rb") as f:
        raw = f.read()
    if _decode_like(raw, encoding) != "".join(old_lines):
        raise OSError("走査の後に内容が変更されました。もう一度実行してください")
    data = encode_like("".join(fixed_lines), encoding, raw)
    bak = _create_backup(path) if do_backup else None
    tmp = None
    try:
        target = os.path.realpath(path)
        linked = os.stat(target).st_nlink > 1
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(target) or ".",
                                   prefix=".ja-kanji-lint-", suffix=".tmp")
        with os.fdopen(fd, "wb") as f:
            f.write(raw if linked else data)
        shutil.copymode(target, tmp)   # 元ファイルの権限を引き継ぐ
        if linked:
            _overwrite_in_place(target, data, raw, tmp)
            _unlink_quietly(tmp)
        else:
            os.replace(tmp, target)
    except _KeepCopy:
        raise
    except BaseException:
        # 元のファイルは変わっていないため、途中のファイルは残さない
        for leftover in (tmp, bak):
            if leftover:
                _unlink_quietly(leftover)
        raise
    if bak:
        print("backup: %s -> %s" % (_printable(path), _printable(bak)), file=stream)


def _git_env():
    """親プロセスの GIT_DIR などに影響されない環境変数を返す(Git フック内の実行対策)。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    # 部分クローンの設定があると、欠けた .gitignore をリモートから取得しようとし、
    # リポジトリの設定にあるコマンドを実行しうる。取得も通信も禁止する
    env["GIT_NO_LAZY_FETCH"] = "1"
    env["GIT_ALLOW_PROTOCOL"] = ""
    return env


def _path_key(path):
    """パス比較用のキー。macOS では Git が NFC、OS が NFD の名前を返すことがある。"""
    return unicodedata.normalize("NFC",
                                 os.path.normcase(os.path.abspath(path)))


def _inside_git_repo(directory):
    cur = os.path.abspath(directory)
    while True:
        if os.path.exists(os.path.join(cur, ".git")):
            return True
        parent = os.path.dirname(cur)
        if parent == cur:
            return False
        cur = parent


def _find_git():
    """PATH 上の git の絶対パスを返す。無ければ None。

    「git」という名前だけで起動すると、Windows は PATH より先にカレント
    ディレクトリを探すため、走査対象に置かれた git.exe を実行しうる。
    shutil.which も同じ順で探すので使わない。相対パスの PATH 要素も無視する。
    """
    name = "git.exe" if os.name == "nt" else "git"
    for directory in os.environ.get("PATH", os.defpath).split(os.pathsep):
        directory = directory.strip('"')
        full = os.path.join(directory, name)
        if (os.path.isabs(directory) and os.path.isfile(full)
                and os.access(full, os.X_OK)):
            return full
    return None


def _run_git(directory, *args):
    """directory で Git を実行し、標準出力のバイト列を返す。失敗したら None。

    走査対象のリポジトリは信頼できるとは限らない。core.fsmonitor はリポジトリの
    設定から任意のコマンドを実行できるため、必ず無効化して呼び出す。リモートからの
    取得も同じ理由で _git_env が禁止する。
    """
    git = _find_git()
    if git is None:
        return None
    cmd = [git, "-c", "core.fsmonitor=false", "-C", directory, *args]
    try:
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL,
                              capture_output=True, env=_git_env(), timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def _is_entirely_ignored(directory):
    """directory の中身がすべて Git の無視対象か(.gitkeep などは数えない)。"""
    out = _run_git(directory, "ls-files", "-z", "--cached", "--others",
                   "--exclude-standard")
    return out is not None and all(
        p.rsplit(b"/", 1)[-1].startswith(b".git")
        for p in out.split(b"\0") if p)


def git_ignored_paths(directory):
    """directory 配下で Git が無視するパスのキー集合を返す。Git 管理外なら空集合。"""
    out = _run_git(directory, "ls-files", "-z", "--others", "--ignored",
                   "--exclude-standard", "--directory")
    if out is None:
        if _inside_git_repo(directory):
            print("警告: Git を実行できないため .gitignore を適用できません: %s"
                  % _printable(directory), file=sys.stderr)
        return set()
    return {_path_key(os.path.join(directory, os.fsdecode(p)))
            for p in out.split(b"\0") if p}


def _is_walkable_file(path):
    """ディレクトリ走査で見つけたファイルを対象にするか。

    シンボリックリンクは、ディレクトリへのものと同じくたどらない。リンク先が
    走査対象の外にあると、--fix で無関係なファイルを書き換えるため。FIFO などの
    特殊ファイルは、開くと書き込み側を待ち続けるため除く。
    """
    try:
        return stat.S_ISREG(os.lstat(path).st_mode)
    except OSError:
        return True   # 読み取り時にエラーとして報告する


class _Excludes(object):
    """--exclude の値との照合。名前だけの値と、区切りを含むパスを受け付ける。"""

    def __init__(self, values):
        self.names, self.paths = {}, {}   # 照合する値 → 指定された値の一覧
        self.unused = []                  # まだ一致していない、指定された値
        for value in values or ():
            key = value.replace(os.altsep, os.sep) if os.altsep else value
            key = unicodedata.normalize("NFC", key.rstrip(os.sep))
            if key:
                found = self.paths if os.sep in key else self.names
                found.setdefault(key, []).append(value)
                self.unused.append(value)

    def under(self, directory):
        """directory を走査するときの、パスのキーから指定された値への辞書を返す。

        「docs/api」のようなパスは、カレントか走査対象のディレクトリから数える。
        """
        out = {}
        for key, values in self.paths.items():
            for base in ("", directory):
                out.setdefault(_path_key(os.path.join(base, key)), []).extend(values)
        return out

    def match(self, root, name, keys):
        """root の name を除外するか。下の階層を指す値も、一致したものとする。"""
        values = list(self.names.get(unicodedata.normalize("NFC", name), ()))
        if keys:
            full = _path_key(os.path.join(root, name))
            values += keys.get(full, ())
            if values:
                values += [v for key, found in keys.items()
                           if key.startswith(full + os.sep) for v in found]
        if values and self.unused:
            self.unused = [v for v in self.unused if v not in values]
        return bool(values)


def iter_files(paths, extra_excludes, missing, tool_path=None,
               use_gitignore=True, unreadable=None):
    """走査対象ファイルを列挙する。存在しないパスは missing に追記する。

    ディレクトリ走査ではツール本体と Git の無視対象を除外する。プロジェクト直下に
    置かれた場合でも、同じディレクトリの他のファイルは走査する。直接指定された
    ファイルやディレクトリは、無視対象でも走査する。一覧を取得できない
    ディレクトリは unreadable に追記する。どれにも一致しない --exclude の値は、
    綴りの誤りや対応していないワイルドカードなどとみて警告する。
    """
    def on_error(ex):
        print("警告: ディレクトリを読み取れません: %s (%s)"
              % (_printable(ex.filename), ex.strerror), file=sys.stderr)
        if unreadable is not None:
            unreadable.append(ex.filename)

    excludes = _Excludes(extra_excludes)
    walked = False
    tool = os.path.realpath(tool_path or __file__)
    for p in paths:
        if os.path.isfile(p):
            yield p
            continue
        if not os.path.isdir(p):
            missing.append(p)
            print("警告: 存在しないパス: %s" % _printable(p), file=sys.stderr)
            continue
        ignored = git_ignored_paths(p) if use_gitignore else set()
        if ignored and _is_entirely_ignored(p):
            # 「gen/*」のように中身が無視対象でも、直接指定されたら走査する
            ignored = set()
        walked = True
        keys = excludes.under(p)
        for root, dirs, files in os.walk(p, onerror=on_error):
            # 入れ子のリポジトリ(サブモジュールなど)には、その .gitignore も適用する
            if use_gitignore and root != p \
                    and (".git" in dirs or ".git" in files):
                ignored |= git_ignored_paths(root)
            dirs[:] = sorted(
                d for d in dirs
                if not excludes.match(root, d, keys) and d not in DEFAULT_EXCLUDES
                and not (ignored and _path_key(os.path.join(root, d)) in ignored))
            for name in sorted(files):
                full = os.path.join(root, name)
                if excludes.match(root, name, keys):
                    continue
                if ignored and _path_key(full) in ignored:
                    continue
                if name == os.path.basename(tool) \
                        and os.path.realpath(full) == tool:
                    continue
                if _is_walkable_file(full):
                    yield full
    if walked:
        for value in excludes.unused:
            print("警告: --exclude に一致するファイルやディレクトリがありません: %s"
                  % _printable(value), file=sys.stderr)


# ---------------------------------------------------------------------------
# 5. selftest
# ---------------------------------------------------------------------------

def _selftest_gitignore():
    """.gitignore 関連のテスト。Git が使えない環境では省略する。"""
    git_path = _find_git()
    if not git_path:
        print("SKIP: git が無いため .gitignore のテストを省略")
        return True
    ok = True

    def check(label, got, expected):
        nonlocal ok
        if got != expected:
            ok = False
            print("FAIL: %s: %r" % (label, got))

    with tempfile.TemporaryDirectory() as d:
        def git(*cmd, cwd=d):
            return subprocess.run([git_path, "-C", cwd, *cmd],
                                  stdin=subprocess.DEVNULL, capture_output=True,
                                  env=_git_env()).returncode

        def write(rel, text="关门\n"):
            p = os.path.join(d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as h:
                h.write(text)
            return p

        def names(paths, **kwargs):
            return sorted(os.path.relpath(x, d).replace(os.sep, "/")
                          for x in iter_files(paths, [], [], **kwargs))

        if git("init", "-q") != 0:
            print("SKIP: git init に失敗したため .gitignore のテストを省略")
            return True
        for rel in ("src/keep.md", "generated/sub/a.md", "ignored.md",
                    "tracked.md", "nested/keep.md", "nested/gen/a.md",
                    unicodedata.normalize("NFD", "ガイド.ignored.md")):
            write(rel)
        write(".gitignore", "generated/\nignored.md\ntracked.md\n*.ignored.md\n")
        git("add", "-f", "tracked.md")
        git("init", "-q", cwd=os.path.join(d, "nested"))
        write("nested/.gitignore", "gen/\n")

        # 無視対象を除外する。追跡済みファイルは無視パターンに一致しても残す
        check(".gitignore の適用", names([d]),
              [".gitignore", "nested/.gitignore", "nested/keep.md",
               "src/keep.md", "tracked.md"])
        everything = set(names([d], use_gitignore=False))
        check("--no-gitignore 相当",
              {"generated/sub/a.md", "ignored.md", "nested/gen/a.md"}
              <= everything, True)
        # 直接指定されたパスは無視対象でも走査する
        check("無視ディレクトリの直接指定",
              names([os.path.join(d, "generated")]), ["generated/sub/a.md"])
        check("無視ファイルの直接指定",
              names([os.path.join(d, "ignored.md")]), ["ignored.md"])
        # 「dir/*」の形で中身だけが無視対象でも、直接指定なら走査する
        for rel in ("star/a.md", "star/sub/b.md", "part/a.md", "part/a.tmp.md"):
            write(rel)
        write("star/.gitkeep", "")
        write(".gitignore", "generated/\nignored.md\ntracked.md\n*.ignored.md\n"
                            "star/*\n!star/.gitkeep\n*.tmp.md\n")
        check("中身がすべて無視対象の直接指定", names([os.path.join(d, "star")]),
              ["star/.gitkeep", "star/a.md", "star/sub/b.md"])
        check("一部が無視対象の直接指定", names([os.path.join(d, "part")]),
              ["part/a.md"])
        check("親からの走査では除外", [x for x in names([d]) if "star" in x],
              ["star/.gitkeep"])
        # 走査対象のリポジトリ設定にあるコマンドを実行しない
        if os.name == "posix":
            marker = os.path.join(d, "fsmonitor-ran")
            hook = write("hook.sh", "#!/bin/sh\n: > '%s'\n" % marker)
            os.chmod(hook, 0o755)
            git("config", "core.fsmonitor", hook)
            git_ignored_paths(d)
            check("core.fsmonitor を実行しない", os.path.exists(marker), False)
            # 欠けた .gitignore をリモートから取得するときのコマンドも実行しない
            lazy = os.path.join(d, "lazy")
            write("lazy/sub/.gitignore", "x\n")
            write("lazy/sub/a.md")
            git("init", "-q", cwd=lazy)
            git("add", "sub/.gitignore", cwd=lazy)
            git("update-index", "--skip-worktree", "sub/.gitignore", cwd=lazy)
            os.unlink(os.path.join(lazy, "sub", ".gitignore"))
            shutil.rmtree(os.path.join(lazy, ".git", "objects"))
            os.makedirs(os.path.join(lazy, ".git", "objects"))
            for key, value in (("core.repositoryformatversion", "1"),
                               ("extensions.partialClone", "origin"),
                               ("remote.origin.promisor", "true"),
                               ("protocol.ext.allow", "always"),
                               ("remote.origin.url", "ext::%s" % hook)):
                git("config", key, value, cwd=lazy)
            git_ignored_paths(lazy)
            check("遅延取得のコマンドを実行しない", os.path.exists(marker), False)
    return ok


def selftest():
    ok = True
    cases = [
        ("ソフトの関数を実行する", [], []),
        ("开发人员と关门时间", ["开", "员", "关", "门", "时", "间"], []),
        ("质量と品質、质的处理", ["质", "质", "处"], []),
        ("头发と発展の区别", ["头", "别"], []),   # 发は「要確認」、区は日中共通字で対象外
        ("这们东西很好", ["东"], ["这", "们", "很"]),
        ("設定値は温度です", [], []),
        ("简体字の字", ["简"], []),
    ]
    for text, expect_fix, expect_susp in cases:
        got = scan_text(text, False)
        fixes = [s for _i, k, s, _d in got if k == "fix"]
        susps = [s for _i, k, s, _d in got if k == "suspicious"]
        if fixes != expect_fix or susps != expect_susp:
            ok = False
            print("FAIL: %r -> fix=%r susp=%r (期待 fix=%r susp=%r)"
                  % (text, fixes, susps, expect_fix, expect_susp))

    # URL スキームをコメント誤認しない
    lang = (["//"], None)
    spans = list(iter_comment_spans(['url = "https://example.com/開発"'], lang))
    if spans:
        ok = False
        print("FAIL: URL scheme をコメント誤認: %r" % (spans,))

    # ブロックコメントの行跨ぎ
    bodies = ["/* 開発中の機能", "継続 */ code();"]
    spans = list(iter_comment_spans(bodies, (["//"], ("/*", "*/"))))
    if len(spans) != 2 or spans[0][0] != 0 or spans[1][0] != 1:
        ok = False
        print("FAIL: ブロックコメント: %r" % (spans,))

    # 文字列リテラル内の # をコメント誤認しない
    spans = list(iter_comment_spans(['color = "#FF0000"  # 顔色'], (["#"], None)))
    if spans != [(0, 19, 23)]:
        ok = False
        print("FAIL: # コメント位置: %r" % (spans,))

    # アポストロフィで引用符判定が崩れても // コメントを検出する
    spans = list(iter_comment_spans(["x = it's fine; // 開発メモ"],
                                    (["//"], None)))
    if len(spans) != 1 or spans[0][1] != 15:
        ok = False
        print("FAIL: アポストロフィ行: %r" % (spans,))

    # 旧字体(人名に使われうる字)は AMBIGUOUS で自動修正しない
    for word in ("西澤さん", "新澤菜央", "廣瀬聖七", "與儀ケイラ", "櫻坂46", "岸田國士",
                 "貞野遙香", "渡邊", "田中國男", "國分", "圓谷", "北條", "團伊玖磨",
                 "關根", "靜香", "兒玉", "瀨戸", "光榮"):
        got = scan_text(word, False)
        if got:
            ok = False
            print("FAIL: 人名の旧字体を報告: %s %r" % (word, got))
    for word, ch in (("近邊波面", "邊"), ("周邊", "邊"), ("廣告", "廣"), ("毛澤東", "澤"),
                     ("中國", "國"), ("實現", "實"), ("關於", "關")):
        if ch not in [s for _i, k, s, _d in scan_text(word, False)
                      if k == "ambiguous"]:
            ok = False
            print("FAIL: 中国語の旧字体を見逃した: %s" % word)

    # 3個以上の句読点は意図した表現として検出も修正もしない
    a = argparse.Namespace(fix_words=False, punct=False, width=False,
                           no_typos=False)
    for text in ("お待ちください。。。", "あの、、、", "えっと、、、。", "ただ、。。"):
        if scan_dup_punct(text) != [] and text != "ただ、。。":
            ok = False
            print("FAIL: 3個以上の句読点を報告: %s" % text)
    for text in ("お待ちください。。。", "あの、、、", "えっと、、、。"):
        if fix_region(text, a) != text:
            ok = False
            print("FAIL: 3個以上の句読点を修正: %s" % text)

    # 誤字辞書・重複記号・表記ゆれ
    got = scan_words("後程お送りします")
    if [(s, d) for _i, _k, s, d in got] != [("後程", "後ほど")]:
        ok = False
        print("FAIL: 誤字辞書: %r" % (got,))
    if len(scan_dup_punct("確認。。完了、、")) != 2:
        ok = False
        print("FAIL: 重複記号の検出")
    if len(scan_dup_particles("設定のの確認")) != 1:
        ok = False
        print("FAIL: 助詞重複の検出")
    if scan_dup_particles("終了したものの、動作は速い") != []:
        ok = False
        print("FAIL: 「ものの」の除外")

    a = argparse.Namespace(fix_words=False, punct=False, width=False,
                           no_typos=False)
    if fix_region("後程。。ＡＢＣ", a) != "後程。ＡＢＣ":
        ok = False
        print("FAIL: fix_region(辞書OFF)")
    a = argparse.Namespace(fix_words=True, punct=False, width=True,
                           no_typos=False)
    if fix_region("後程。。ＡＢＣｶﾞ", a) != "後ほど。ABCガ":
        ok = False
        print("FAIL: fix_region(辞書ON/widthON)")
    if fix_region("半角ｶﾀｶﾅ", a) != "半角カタカナ":
        ok = False
        print("FAIL: 半角カナ(ﾀ)")

    # --no-typos は重複句読点の修正も止める(報告なしの書き換え防止)
    a = argparse.Namespace(fix_words=False, punct=False, width=False,
                           no_typos=True)
    if fix_region("確認。。です", a) != "確認。。です":
        ok = False
        print("FAIL: fix_region(--no-typos で句読点を修正しない)")

    # 1行に複数のコメント領域があると、修正で後続のオフセットがずれないか
    a = argparse.Namespace(fix_words=False, punct=False, width=False,
                           no_typos=False)
    line = "a = 1; /* memo。。 */ b = 2; // 確認。。"
    spans = [(s, e) for _i, s, e
             in iter_comment_spans([line], (["//"], ("/*", "*/")))]
    got = apply_spans(line, spans, a)
    if got != "a = 1; /* memo。 */ b = 2; // 確認。":
        ok = False
        print("FAIL: 複数コメント領域の修正(オフセットずれ): %r" % got,)

    # 濁点・半濁点は結合して1件として報告し、修正結果と候補が一致する
    if scan_width("ｶﾞﾊﾟ") != [(0, "width", "ｶﾞ", "ガ"),
                              (2, "width", "ﾊﾟ", "パ")]:
        ok = False
        print("FAIL: scan_width(濁点結合): %r" % (scan_width("ｶﾞﾊﾟ"),))

    # 日本語として標準的な共有字は自動修正しない(几帳面・据え置き等)
    for word in ("机上の空論", "机の上", "勉強机", "若干", "若干部分", "若干杯",
                 "干渉", "機能干渉", "干す", "物干し", "梅干し", "据える",
                 "据え置き", "見据える", "回数据え置き", "几帳面", "床几", "皇后",
                 "太后", "迹部", "垂迹", "于保", "涌き水", "冲方丁", "并河",
                 "脳裡", "脚註", "註解", "奇蹟", "桧山"):
        got = scan_text(word, False)
        if got:
            ok = False
            print("FAIL: 正しい日本語を報告: %s %r" % (word, got))
    # 同じ字でも中国語の語や単独の用法は「要確認」として報告する
    for word, ch in (("手机", "机"), ("机器", "机"), ("数据", "据"),
                     ("根据", "据"), ("干净", "干"), ("几乎", "几"),
                     ("用于", "于"), ("痕迹", "迹"), ("時間后", "后"),
                     ("設定并保存", "并"), ("這裡", "裡"), ("註冊", "註")):
        if ch not in [s for _i, k, s, _d in scan_text(word, False)
                      if k == "ambiguous"]:
            ok = False
            print("FAIL: 中国語の用法を見逃した: %s" % word)
    # 「楼」は日本語の標準字。旧字体の「樓」は報告のみで自動修正しない
    if scan_text("楼閣", False) != [] or \
            [(k, d) for _i, k, _s, d in scan_text("樓閣", False)] \
            != [("ambiguous", ["楼"])]:
        ok = False
        print("FAIL: 楼/樓の扱い")

    # 簡体字にしかない字は検出する
    got = scan_text("账链获", False)
    if [k for _i, k, _s, _d in got] != ["suspicious"] * 3:
        ok = False
        print("FAIL: 簡体字のみの字: %r" % (got,))
    # 日本語や台湾でも使う字を「中華圏専用字」と誤判定しない
    got = scan_text("森鷗外草彅剛𠮷野家髙橋山﨑德濵栁𠮟塡剝頰俱吞搔瘦麴荔榨涉每"
                    "骨粗鬆症噓繫顚", False)
    if got != []:
        ok = False
        print("FAIL: 正当な字を誤検出: %r" % (got,))

    # 旧字体・人名・専門用語・台湾と共有する字は自動修正しない
    a = argparse.Namespace(fix_words=False, punct=False, width=False,
                           no_typos=False)
    for word in ("森鷗外", "草彅剛", "渡邊", "骨粗鬆症", "欠缺", "高坏", "桧山",
                 "泪橋", "國分", "實", "與謝野", "遙", "奇蹟", "脚註", "溫泉",
                 "晚", "日历", "广", "无"):
        if fix_region(word, a) != word:
            ok = False
            print("FAIL: 正当な語を書き換えた: %s -> %s"
                  % (word, fix_region(word, a)))
    if fix_region("驱动", a) != "駆動":
        ok = False
        print("FAIL: 驱 の修正先: %s" % fix_region("驱动", a))
    if [k for _i, k, _s, _d in scan_text("日历", False)] != ["ambiguous"]:
        ok = False
        print("FAIL: 历 は複数候補として報告する")

    # --no-typos 指定時は語の修正も行わない(無報告の書き換え防止)
    a = argparse.Namespace(fix_words=True, punct=False, width=False,
                           no_typos=True)
    if fix_region("後程", a) != "後程":
        ok = False
        print("FAIL: --no-typos で語を書き換えた")

    with tempfile.TemporaryDirectory() as d:
        def run(name, text, *flags):
            p = os.path.join(d, name)
            with open(p, "w", encoding="utf-8", newline="") as h:
                h.write(text)
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(list(flags) + [p])
            with open(p, encoding="utf-8", newline="") as h:
                return code, h.read()

        def check(label, got_text, expected):
            nonlocal ok
            if got_text != expected:
                ok = False
                print("FAIL: %s: %r" % (label, got_text))

        # ツールと同じディレクトリの他のファイルも走査する
        tool = os.path.join(d, "tool.py")
        doc = os.path.join(d, "a.md")
        for p in (tool, doc):
            with open(p, "w", encoding="utf-8") as h:
                h.write("关门\n")
        check("ツール配置ディレクトリの走査",
              list(iter_files([d], [], [], tool_path=tool)), [doc])
        os.unlink(tool)
        os.unlink(doc)

        # URL・リンク先・Markdown のコード・JSON のキーは書き換えない
        check("Markdown の保護", run(
            "b.md", "[x](https://example.com/关门) `关门` 关门\n```\n关门\n```\n",
            "--fix")[1],
            "[x](https://example.com/关门) `关门` 関門\n```\n关门\n```\n")
        check("JSON キーの保護", run("c.json", '{"关门": "关门"}\n', "--fix")[1],
              '{"关门": "関門"}\n')

        # 複数行文字列の中身はコメントとして扱わない
        check("Python の複数行文字列", run(
            "d.py", 'S = """\n# 关门\n"""\n# 关门\n', "--fix")[1],
            'S = """\n# 关门\n"""\n# 関門\n')
        check("テンプレートリテラル", run(
            "e.ts", "const s = `\n// 关门\n`; // 关门\n", "--fix")[1],
            "const s = `\n// 关门\n`; // 関門\n")

        # --l10n は翻訳ファイルの値だけを走査・修正する
        for name, text, expected in (
                ("f.po", 'msgid "关门"\nmsgstr "关门"\n',
                 'msgid "关门"\nmsgstr "関門"\n'),
                ("g.properties", "关门=关门\n", "关门=関門\n"),
                ("h.yml", "关门: 关门\n", "关门: 関門\n"),
                ("i.strings", '"关门" = "关门";\n', '"关门" = "関門";\n'),
                ("j.xliff", "<source>关门</source><target>关门</target>\n",
                 "<source>关门</source><target>関門</target>\n"),
                ("k.arb", '{"关门": "关门"}\n', '{"关门": "関門"}\n'),
                ("l.resx", '<data name="关门"><value>关门</value></data>\n',
                 '<data name="关门"><value>関門</value></data>\n'),
                ("m.ftl", "关门 = 关门\n", "关门 = 関門\n")):
            check("--l10n %s" % name, run(name, text, "--l10n", "--fix")[1],
                  expected)
        check("--l10n なしの .po", run("n.po", 'msgstr "关门"\n')[0], 0)

        # CI で正当な日本語を許容できる
        check("既定の終了コード", run("o.md", "學の上\n")[0], 1)
        check("--fail-on", run("p.md", "學の上\n", "--fail-on", "fix")[0], 0)
        check("--ignore-chars", run("q.md", "學の上\n", "--ignore-chars", "學")[0],
              0)
        check("--ignore-chars の修正除外", run(
            "r.md", "关门\n", "--ignore-chars", "关", "--fix")[1], "关門\n")

        # --ignore-chars は、字を含む検出のすべての種別で報告と修正の両方に効く
        for label, text, chars, options, expected in (
                ("全角", "Ａの１\n", "Ａ", ["--width"], "Ａの1\n"),
                ("半角カナの濁点", "ｶﾞとｷﾞとｶ\n", "ﾞ", ["--width"], "ｶﾞとｷﾞとカ\n"),
                ("誤字辞書", "後程、関门\n", "程", ["--fix-words"], "後程、関門\n"),
                ("重複句読点", "です。。はい、、\n", "。", [], "です。。はい、\n")):
            check("--ignore-chars の修正除外(%s)" % label, run(
                "r2.md", text, "--ignore-chars", chars, "--fix", *options)[1],
                expected)
            check("--ignore-chars の報告除外(%s)" % label, run(
                "r2.md", text, "--ignore-chars", chars + "门１ｶ、",
                *options)[0], 0)
            check("--ignore-chars なしの報告(%s)" % label, run(
                "r2.md", text, *options)[0], 1)
        check("--ignore-chars の報告除外(括弧)", run(
            "r3.md", "「あ\n", "--ignore-chars", "「")[0], 0)

        # .properties は空白だけでもキーと値を区切れる
        check("--l10n .properties の空白区切り", run(
            "g2.properties",
            "关门 关门の値\n关\\ 门\t关=x\n  关 : 关\n关\\=门 = 关\n"
            "关\\\n  门 关\n# 关门\n关门\n", "--l10n", "--fix")[1],
            "关门 関門の値\n关\\ 门\t関=x\n  关 : 関\n关\\=门 = 関\n"
            "关\\\n  门 関\n# 关门\n关门\n")

        # 入れ子にできる言語では、内側の終了記号でコメントを終わらせない
        nested = '/* あ /* い */ 关门 */ s = "关门"; /* う\n/* え\n*/ 关门\n*/ 关门\n'
        for ext in (".swift", ".rs", ".kt", ".scala", ".dart"):
            check("入れ子のコメント %s" % ext, run(
                "n1" + ext, nested, "--fix")[1],
                '/* あ /* い */ 関門 */ s = "关门"; /* う\n/* え\n*/ 関門\n'
                '*/ 关门\n')
        check("入れ子にできない言語", run(
            "n2.c", "/* あ /* い */ 关门 */\n", "--fix")[1],
            "/* あ /* い */ 关门 */\n")
        # 閉じない「/*」があっても、残りのコードをコメントとみなさない
        check("閉じない入れ子のコメント", run(
            "n3.rs", '/* あ /* い */\nlet s = "关门";\n/* 关门 */\n', "--fix")[1],
            '/* あ /* い */\nlet s = "关门";\n/* 関門 */\n')

        # --words の空キーは検索が終わらなくなるため拒否する
        words = os.path.join(d, "words.json")
        with open(words, "w", encoding="utf-8") as h:
            h.write('{"": "x"}')
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                main(["--words", words, words])
            check("--words の空キー", "受理された", "拒否")
        except SystemExit as ex:
            check("--words の空キー", ex.code, 2)
        # 文字列でない正字(null など)で本文を「None」に書き換えない
        for value in ("null", "1", '["x"]'):
            with open(words, "w", encoding="utf-8") as h:
                h.write('{"没有語": %s}' % value)
            try:
                with contextlib.redirect_stderr(io.StringIO()):
                    main(["--words", words, words])
                check("--words の正字 %s" % value, "受理された", "拒否")
            except SystemExit as ex:
                check("--words の正字 %s" % value, ex.code, 2)
        TYPO_WORDS.pop("没有語", None)
        os.unlink(words)

        # 訳文の変数名とタグの属性は書き換えず、分岐の中の訳文は修正する
        for name, text, expected in (
                ("s1.ftl", 'a = { $关 }关 { -关 } { "关" }\nb = { $关 ->\n'
                 "    [关] 关\n   *[other] 关\n }\n",
                 'a = { $关 }関 { -关 } { "関" }\nb = { $关 ->\n'
                 "    [关] 関\n   *[other] 関\n }\n"),
                ("s2.xliff", '<target>关<x id="关"/><g id="关">关</g><x\n  id="关"/>关'
                 '<ph id="1">{关}</ph></target>\n',
                 '<target>関<x id="关"/><g id="关">関</g><x\n  id="关"/>関'
                 '<ph id="1">{关}</ph></target>\n'),
                ("s3.arb", '{"a": "{关, select, 男门 {关 {关}} other {关}}"}\n',
                 '{"a": "{关, select, 男门 {関 {关}} other {関}}"}\n'),
                ("s4.po", 'msgstr ""\n"关 {n, plural,"\n"other {关 %(关)s}}"\n',
                 'msgstr ""\n"関 {n, plural,"\n"other {関 %(关)s}}"\n'),
                ("s5.yml", 'a: "关%{关} %关% 50%关"\nb: {x: 关, y: "{关}关"}\n'
                 "c: >\n  {n, plural,\n    other {关}}\n",
                 'a: "関%{关} %关% 50%関"\nb: {x: 関, y: "{关}関"}\n'
                 "c: >\n  {n, plural,\n    other {関}}\n"),
                ("s6.strings", '"k" = "关{关}<b id=\\"关\\">关</b>";\n',
                 '"k" = "関{关}<b id=\\"关\\">関</b>";\n'),
                ("s7.properties", "a={关}关 {0}\nb={关\n", "a={关}関 {0}\nb={関\n"),
                ("s8.stringsdict", "<string>关%#@关@</string>\n",
                 "<string>関%#@关@</string>\n")):
            check("--l10n のプレースホルダー %s" % name,
                  run(name, text, "--l10n", "--fix")[1], expected)
        check("JSON のプレースホルダー", run(
            "s9.json", '{"a": "关{关}{{关}}", "b": "{\\"k\\": \\"关\\"}"}\n',
            "--fix")[1], '{"a": "関{关}{{关}}", "b": "{\\"k\\": \\"関\\"}"}\n')
        check("プレースホルダーの報告", run(
            "s10.json", '{"a": "{关}の"}\n')[0], 1)

        # Python 3.12 からの f-string は、式の中で同じ引用符を使える
        for text, expected in (
                ('x = f"{d["#关"]}" # 关\n', 'x = f"{d["#关"]}" # 関\n'),
                ("x = rf'{f'{a['# 关']:>{w}}'}# 关' # 关\n",
                 "x = rf'{f'{a['# 关']:>{w}}'}# 关' # 関\n"),
                ('x = f"{{" # 关\n', 'x = f"{{" # 関\n'),
                ('x = f"{a:\'>9}# 关" # 关\n', 'x = f"{a:\'>9}# 关" # 関\n'),
                ('x = f"{d[  # 关\n', 'x = f"{d[  # 関\n')):
            check("f-string %r" % text, run("t1.py", text, "--fix")[1], expected)

        # 式を埋め込んだ文字列。外側と同じ引用符が式の中にあっても、文字列の中は
        # 書き換えず、後ろのコメントだけを直す
        for ext, code in (
                (".kt", 'a = "${d["//关"]}//关"'),
                (".kt", 'a = "${if (b) "/*关" else "\\"${e["//关"]}"}"'),
                (".kt", 'a = "${c == \'"\'}//关"'),
                (".kt", 'a = "\\${" + "${"'),
                (".kt", 'a = """\n${if (b) """//关""" else ""}\n//关"""'),
                (".swift", 'a = "\\(f(x, y: "//关"))//关"'),
                (".swift", 'a = "\\\\(" + #"\\("#'),
                (".dart", "a = '${d['//关']}' \"${d[\"//关\"]}\""),
                (".dart", "a = r'${'"),
                (".scala", 'a = s"$${ ${d("//关")}" + "${"'),
                (".cs", 'a = $"{{{(b ? "//关" : "x"),5:N2}//关"'),
                (".cs", 'a = $@"C:\\{d["//关"]}""//关\\"'),
                (".cs", 'a = "{" + d["//关"]'),
                (".scss", '$a: "#{map-get($m, "//关")}";'),
                (".js", 'a = `${b ? `//关` : ""}//关`'),
                (".ts", 'a = `\n${b.map(x => `\n//关 ${x}\n`).join("`")}\n//关`'),
                (".jsx", "a = `${ // it's `\n b.replace(/`/g, '}')}//关`"),
                (".vue", "a = `${{b: '}'}[`//关`]}`; c = `\\${`"),
                (".php", '$a = "{$d["//关"]}${d["//关"]}//关";'),
                (".py", 'a = f"""\n{d["""#关"""]}\n#关"""')):
            mark = "#" if ext == ".py" else "//"
            check("埋め込み式 %s %s" % (ext, code),
                  run("t1" + ext, "%s %s 关\n" % (code, mark), "--fix")[1],
                  "%s %s 関\n" % (code, mark))
        check("埋め込み式 .rb", run(
            "t1.rb", 'a = "#{d.map { |x| "#关#{x}" }}#关" # 关\n'
                     'b = `ls #{d["#关"]}` + \'#{\' # 关\n'
                     'c("#{d["#k"]}", <<~EOS) # 关\n#关\nEOS\n', "--fix")[1],
            'a = "#{d.map { |x| "#关#{x}" }}#关" # 関\n'
            'b = `ls #{d["#关"]}` + \'#{\' # 関\n'
            'c("#{d["#k"]}", <<~EOS) # 関\n#关\nEOS\n')
        # Ruby の % 記法と正規表現の中は書き換えない。剰余・除算・シンボルを文字列の
        # 開始と読み違えて、後ろのコメントを見落とすこともない
        for code in (
                'a = %(#{x} 关 (#关) #{d["#关"]} #关)', "a = %w[#关 关] + %q(#{关)",
                "a = %W[\n  #关\n  #{x}关\n]", "a = b.sub(/[^#]关#{c}#关/, %|#关|)",
                "puts %r{#关}, /#{x}关/ if / #关/ =~ y", "a = b.size / 2", "a = 9 % (2)",
                "a = b.reduce(:/)", "a = b[0] / c / 2"):
            check("Ruby の文字列 " + code,
                  run("t1.rb", code + " # 关/)\n", "--fix")[1], code + " # 関/)\n")
        check("Ruby の閉じない % 記法", run(
            "t1.rb", "a %(b # 关\n=begin\n关)\n=end\nc = 1 # 关\n", "--fix")[1],
            "a %(b # 関\n=begin\n関)\n=end\nc = 1 # 関\n")

        # 式は次の行へ続いてもよい。式の中の本物のコメントは直す
        for name, text, expected in (
                ("t1.kt", 'a = "${if (b) "//关" // 关\n  else "//关"}//关" // 关\n',
                 'a = "${if (b) "//关" // 関\n  else "//关"}//关" // 関\n'),
                ("t1.rb", 'a = "#{b("#关", # 关\n  "#关")}#关" # 关\n',
                 'a = "#{b("#关", # 関\n  "#关")}#关" # 関\n'),
                ("t1.py", 'a = f"{b["#关",  # 关\n  "#关"]}#关" # 关\n',
                 'a = f"{b["#关",  # 関\n  "#关"]}#关" # 関\n'),
                ("t1.js", 'a = `//关\n${b(`//关`, /* 关 */ // 关`\n`//关`)}//关`; // 关\n',
                 'a = `//关\n${b(`//关`, /* 関 */ // 関`\n`//关`)}//关`; // 関\n')):
            check("行をまたぐ埋め込み式 " + name, run(name, text, "--fix")[1],
                  expected)
        # 式が閉じないときは、行単位の判定に戻して後ろのコメントを見落とさない
        check("閉じない埋め込み式", run(
            "t1.js", "a = `${`; // 关\nb = `${)`; // 关\n", "--fix")[1],
            "a = `${`; // 関\nb = `${)`; // 関\n")

        # 中国語ロケールのディレクトリの中から「.」を走査しても除外する
        for sub, expected in (("zh-Hans.lproj", 0), ("zh-tools", 1)):
            os.makedirs(os.path.join(d, sub))
            with open(os.path.join(d, sub, "a.strings"), "w",
                      encoding="utf-8") as h:
                h.write('"a" = "关の";\n')
            with contextlib.chdir(os.path.join(d, sub)), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = main([".", "--l10n"])
            check("%s の中からの走査" % sub, code, expected)
            shutil.rmtree(os.path.join(d, sub))

        # 日本語の語に含まれる字は、中華圏専用の字として報告しない
        for text, expected in (("哪吒と喇嘛と爪哇の咯血、作么生\n", 0),
                               ("哪个の\n", 1), ("好呀の\n", 1)):
            check("日本語の語 %r" % text, run("u1.md", text)[0], expected)

        # UTF-16/32 はバイト順・BOM の有無・改行を保持して修正する
        wide = os.path.join(d, "wide.md")
        for enc, bom, codec in (("utf-16", codecs.BOM_UTF16_LE, "utf-16-le"),
                                ("utf-16", codecs.BOM_UTF16_BE, "utf-16-be"),
                                ("utf-16-le", b"", "utf-16-le"),
                                ("utf-16-be", codecs.BOM_UTF16_BE, "utf-16-be"),
                                ("utf-32", codecs.BOM_UTF32_BE, "utf-32-be")):
            with open(wide, "wb") as h:
                h.write(bom + "关门\r\n".encode(codec))
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(["--encoding", enc, "--fix", wide])
            with open(wide, "rb") as h:
                check("%s の書き戻し" % enc, (code, h.read()),
                      (1, bom + "関門\r\n".encode(codec)))
        with open(wide, "wb") as h:
            h.write("a\x00b".encode("utf-16"))
        with contextlib.redirect_stdout(io.StringIO()):
            check("UTF-16 のバイナリ判定",
                  main(["--encoding", "utf-16", wide]), 2)
        os.unlink(wide)

        # 文字リテラル・生文字列・引用符・行コメントの字句(対象は「門」だけ)
        for name, text in (
                ("a.clj", '(str \\" "a ; 关") ; 门\n(f \\; "关")\n'),
                ("a.el", '(f ?\\" "a ; 关") ; 门\n(f ?; "关")\n'),
                ("a.scm", '(f #\\" "a ; 关") ; 门\n'),
                ("a.erl", 'f($", "a % 关"). % 门\nf($%, "关").\n'),
                ("a.rb", 'x = ?# ; y = "关"\nz = e? # 门\n'),
                ("a.swift", 'let a = #"say "hi // 关" x"# // 门\n'),
                ("a.rs", 'let a = r#"say "hi // 关" x"#; // 门\n'),
                ("a.cpp", 'f(R"(a"b // 关)", 1\'000, "a // 关"); // 门 \\\n门\n'),
                ("a.scala", "f('foo, \"a // 关\") // 门\n"),
                ("a.hs", 'x = a --> "关"\ny = b |-- "关" --- 门\n'),
                ("a.sql", "select `a -- 关`, [b -- 关], a[1] -- 门\n"),
                ("a.mk", "A = x\\#关 # 门 \\\n门\n"),
                ("a.lua", "a = [===[\n-- 关\n]===] -- 门\n--[===[\n门 ]]\n]===] b = \"关\"\n"),
                ("a.php", '<?php // 门 ?> <b>关</b> <?php echo "关"; # 门\n'),
                ("a.yml", "a: don't # can't 门\nn: [ \"a\n  # 关\n  b\" ] # 门\n"
                          "m: [ x\nz: 1 # 门\n"),
                ("a.ini", "a = don't # can't\n# 门\n"),
                ("a.conf", "a don't # can't 门\n")):
            check("字句 %s" % name, run(name, text, "--fix")[1],
                  text.replace("门", "門"))

        # 文書のコード・参照先の保護(対象は「門」だけ)
        for name, text, flags in (
                ("b.tex", "\\cite{关} \\bibitem{关} \\citep[a][b]{关} 门\n"
                          "\\graphicspath{{关/}{关/}} \\verb|关| 门\n"
                          "\\begin{verbatim}\n关\n\\end{verbatim}\n\\excited{门}か\n"
                          "\\begin{minted}\n门\n", ()),
                ("b.html", '<object data="关"></object><p style="a:url(关)">门</p>\n'
                           '<a target="关">门</a><code>关</code>\n<pre>\n关\n</pre>\n'
                           '<code>门\n', ()),
                ("b.rst", "门 ``关``\n\n.. code-block:: c\n   :caption: 门\n\n   关\n\n   关\n\n"
                          "门::\n\n  关\n\n.. note::\n\n   门\n", ()),
                ("b.adoc", "门 `关`\n\n----\n关\n----\n门\n\n[source]\n关\n\n门の\n----\n门\n", ()),
                ("b.mdx", "[门](关.md)\n\n```\n关\n```\n", ("--ext=.mdx",)),
                ("b.jsonc", '{"关": "门か"}\n', ("--all",)),
                ("b.md", "---\ntitle: 门\nslug: 关\naliases:\n  - /关/\ntags: [门]\n---\n"
                         "[か](\n关.md) 门\n\n[x]:\n  关.md\n\n"
                         "<Foo\n  data-x=\"关\"\n  id=关\n  title=\"门\">\n\n"
                         "{% link 关.md %} 门 {{< ref \"关.md\" >}}\n", ()),
                ("c.md", "[a](#b)\n\n# 门 `x`\n\n## b\n", ()),
                ("d.md", "[a](#关-x)\n\n# 关 `x`\n\n门\n", ()),
                ("b.resx", '<data name="a" type="System.Resources.ResXFileRef, x">\n'
                           "<value>关.png;x</value></data>\n"
                           '<data name="b"><value>门</value></data>\n', ("--l10n",))):
            check("保護 %s" % name, run(name, text, "--fix", *flags)[1],
                  text.replace("门", "門"))

        # 中国語の宣言が及ぶ範囲(対象は「門」だけ)
        for name, text, flags in (
                ("e.md", '`<p lang="zh">` は门\n\n<p>か</p>\n\n'
                         '<div>\n<V lang="zh" />\n门\n</div>\n<p lang="zh">关</p>\n', ()),
                ("e.html", "<table><tr><td lang=zh>关<tr><td>门</table>\n"
                           "<p lang=zh>关<div>门</div>\n"
                           "<ul><li lang=zh>关<ul><li>关</ul>关<li>门か</ul>\n", ()),
                ("e.yml", '{\n  "zh": "关", "ja": "门"\n}\n', ("--l10n",)),
                ("f.yml", "ja:\n  a: |\n    zh: 门\n  b: \"x\n    zh: 门\"\n"
                          "  zh: {\n    a: 关\n  }\n  d: 门\n", ("--l10n",))):
            check("中国語の範囲 %s" % name, run(name, text, "--fix", *flags)[1],
                  text.replace("门", "門"))
        check("対象外の括弧", run("g.html", '<p lang="zh">（关</p><p>か</p>\n')[0], 0)

        # --exclude の名前は正規化して比べ、有効な値には警告しない
        tree = os.path.join(d, "tree")
        for sub in ("docs/api", unicodedata.normalize("NFD", "ガイド")):
            os.makedirs(os.path.join(tree, sub))
            with open(os.path.join(tree, sub, "a.md"), "w", encoding="utf-8") as h:
                h.write("关\n")
        for values, count in ((["ガイド"], 0), (["docs", "docs/api"], 0),
                              (["docs", os.path.join(tree, "docs")], 0),
                              (["typo"], 1)):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                found = list(iter_files([tree], values, []))
            check("--exclude %s" % values[0],
                  (len(found), err.getvalue().count("警告")), (1 + count, count))
        shutil.rmtree(tree)

        # キー・接頭辞・シェルの ${…} など(対象は「門」だけ)
        for name, text, flags in (
                ("h.yml", "? 关\n: 门\n? |\n  关\n: 门\na:\n  ? 关\n    关\n  : 门\n"
                          "b: |\n  ? 门\n", ("--l10n",)),
                ("h.xliff", '<x:source>关</x:source><x:target>门か <x:ph id="1">关</x:ph>'
                            '</x:target>\n<x:target xml:lang="zh">关</x:target> 关\n',
                 ("--l10n",)),
                ("h.sh", "a=${x/ #关/} # 门\nb=${x:-'} # 关'} # 门\nc=${#x} # 门\n"
                         "d=${x:-${y/ #关/}}\"${z/ #关/}\" # 门\necho ${ # 门\n# 门\n", ()),
                ("h.sql", "# 门\nselect 1; # 门\nselect * from #关;\na #> '{关}' -- 门\n"
                          "select '# 关', `# 关`; #\n", ()),
                ("h.adoc", "image::关 図.png[门]\n\n门 image:关 図.png[门] <<关.adoc#x,门>>\n"
                           "[[门]] <<门>> <<门,门か 1.2>>\n", ()),
                ("h.md", "# 关\n\n# 関\n\n[1](#关) [2](#関) 门\n\n# 门\n\n[3](#门)\n", ()),
                ("i.md", "# 门\n\n# 門\n\n# x\n\n[1](#x)\n", ())):
            check("残りの字句 %s" % name, run(name, text, "--fix", *flags)[1],
                  text.replace("门", "門"))

        # ハードリンクを切らず、2つの名前を渡しても1回だけ修正する
        pair = [os.path.join(d, "link%d.md" % n) for n in (1, 2)]
        with open(pair[0], "w", encoding="utf-8") as h:
            h.write("关门か\n")
        try:
            os.link(*pair)
        except OSError:
            print("SKIP: ハードリンクを作れないためテストを省略")
        else:
            with contextlib.redirect_stdout(io.StringIO()):
                code = main([*pair, "--fix"])
            with open(pair[1], encoding="utf-8") as h:
                check("ハードリンク", (code, h.read(), os.path.samefile(*pair)),
                      (1, "関門か\n", True))
            os.unlink(pair[1])
        os.unlink(pair[0])

        # 実際のフォルダ名 __MACOSX を除外する
        mac = os.path.join(d, "mac", "__MACOSX")
        os.makedirs(mac)
        with open(os.path.join(mac, "a.md"), "w", encoding="utf-8") as h:
            h.write("关门\n")
        check("__MACOSX の除外",
              list(iter_files([os.path.join(d, "mac")], [], [])), [])

        # Vue / Lua / Haskell / Ruby のブロックコメント
        for name, text, expected in (
                ("s.vue", "<p>关门</p><!-- 关门 -->\n",
                 "<p>关门</p><!-- 関門 -->\n"),
                ("t.vue", "<!--\n关门\n-->\n<p>关门</p>\n",
                 "<!--\n関門\n-->\n<p>关门</p>\n"),
                ("u.lua", "x = 1 --[[ 关门 ]] y = '关门'\n",
                 "x = 1 --[[ 関門 ]] y = '关门'\n"),
                ("v.lua", "--[==[\n关门 ]] 关门\n]==]\nz = '关门'\n",
                 "--[==[\n関門 ]] 関門\n]==]\nz = '关门'\n"),
                ("w.lua", "s = [[\n-- 关门\n]]\n-- 关门\n",
                 "s = [[\n-- 关门\n]]\n-- 関門\n"),
                ("y.hs", "{- 关门 {- 关门 -} 关门 -} f = \"关门\"\n",
                 "{- 関門 {- 関門 -} 関門 -} f = \"关门\"\n"),
                ("z.hs", "{- a {- b\n关门 -} 关门\n-} g = 关门\n",
                 "{- a {- b\n関門 -} 関門\n-} g = 关门\n"),
                ("a.rb", "=begin\n关门\n=end\nputs '关门'\n",
                 "=begin\n関門\n=end\nputs '关门'\n"),
                ("b.rb", "x =begin\n关门\n=beginning\n关门\n",
                 "x =begin\n关门\n=beginning\n关门\n")):
            check("コメント %s" % name, run(name, text, "--fix")[1], expected)

        # 保護範囲の判定(URL・インラインコード)
        check("URL の保護範囲", protected_spans(["1https://a.jp/关 x"], ".txt"),
              {0: [(0, 15)]})
        check("インラインコード", _md_inline_code_spans("`a` ``b`c`` `d"),
              [(0, 3), (4, 11)])
        check("長い行の保護範囲", protected_spans(["a" * 300000], ".md"), {})

        # GraphQL の # コメント、INI の行頭の ; コメント
        check("GraphQL", run(
            "c.graphql", '# 关门\n"""\n# 关门\n"""\ntype A { x: Int } # 关门\n',
            "--fix")[1],
            '# 関門\n"""\n# 关门\n"""\ntype A { x: Int } # 関門\n')
        check("INI の ; コメント", run(
            "c.ini", "; 关门\n  ; 关门\nkey = 关门 ; 关门\n# 关门\n", "--fix")[1],
            "; 関門\n  ; 関門\nkey = 关门 ; 关门\n# 関門\n")
        # シェルのヒアドキュメントの中身は書き換えない
        check("ヒアドキュメント", run(
            "c.sh", "cat <<EOT # 关门\n# 关门\nEOT\n# 关门\n"
                    "cat <<-'E2'\n# 关门\n\tE2\nx=$((1 << n)) # 关门\n# 关门\n",
            "--fix")[1],
            "cat <<EOT # 関門\n# 关门\nEOT\n# 関門\n"
            "cat <<-'E2'\n# 关门\n\tE2\nx=$((1 << n)) # 関門\n# 関門\n")
        # 閉じないアポストロフィがあっても、後続のコメントを見落とさない
        check("JSX のアポストロフィ", run(
            "c.tsx", "const a = <p>Don't</p>; const s = `\n// 关门\n`;\n// 关门\n",
            "--fix")[1],
            "const a = <p>Don't</p>; const s = `\n// 关门\n`;\n// 関門\n")
        check("閉じない引用符の連続", mask_multiline_strings(
            ["'\\'" * 20000 + "``"], (["//"], None), {"`": True})[0][-1], " ")

        # 改ページ文字などで行番号がずれない
        with open(os.path.join(d, "ff.md"), "w", encoding="utf-8",
                  newline="") as h:
            h.write("a\x0cb c\r\n关\rd")
        got = FileScanner(argparse.Namespace(
            max_size=0, encoding="utf-8", no_skip_zh=False, l10n=False,
            ignore_chars=set(), include_strings=False, punct=False,
            no_typos=False, width=False, fix=True, diff=False,
            fix_words=False)).scan(os.path.join(d, "ff.md"), "doc", None)
        check("行番号", [(f.line_no, f.col) for f in got[0]], [(2, 1)])
        check("改行の保持", "".join(got[2]), "a\x0cb c\r\n関\rd")

        # 末尾に改行がないファイルの diff で行が連結されない
        buf = io.StringIO()
        print_diff("x", ["关门"], ["関門"], buf)
        check("改行なしの diff", buf.getvalue().splitlines()[3:],
              ["-关门", "\\ No newline at end of file",
               "+関門", "\\ No newline at end of file"])

        # 同じファイルを重複して指定しても、バックアップに元の内容を残す
        p = os.path.join(d, "dup.md")
        with open(p, "w", encoding="utf-8") as h:
            h.write("关门\n")
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            main(["--fix", "--backup", p, p])
        with open(p + BACKUP_SUFFIX, encoding="utf-8") as h:
            check("重複パスのバックアップ", h.read(), "关门\n")
        check("重複パスの件数", "合計: 2件" in buf.getvalue(), True)
        os.unlink(p)
        os.unlink(p + BACKUP_SUFFIX)

        # --all が拾ったバイナリはエラーにしない。対象拡張子のバイナリはエラー
        sub = os.path.join(d, "bin")
        os.makedirs(sub)
        for name in (".DS_Store", "b.md"):
            with open(os.path.join(sub, name), "wb") as h:
                h.write(b"\x00\x01")
        with contextlib.redirect_stdout(io.StringIO()):
            check("--all のバイナリ", main(["--all", "--exclude", "b.md", "--",
                                            os.path.join(sub, ".DS_Store")]), 0)
            check("文書拡張子のバイナリ", main([os.path.join(sub, "b.md")]), 2)
        shutil.rmtree(sub)

        # --- コメントではない記号・文字列の中身を書き換えない ---
        def unchanged(label, name, text, *flags):
            check(label, run(name, text, "--fix", *flags)[1], text)

        for label, name, text in (
                ("シェルの $#", "g1.sh", 'if [ $# -eq 0 ]; then echo "关门"; fi\n'),
                ("シェルの ${x#…}", "g2.sh", "y=${x#关门}\n"),
                ("シェルの語の途中の #", "g3.sh", "echo \"a\"#关门 a\\ #关门\n"),
                ("YAML の語の途中の #", "g4.yml", "title: C#关门\n"),
                ("PHP の属性", "g5.php", '#[Route("/关门")]\n'),
                ("TOML の複数行文字列", "g6.toml",
                 "a = \"\"\"\n# 关门\n\"\"\"\nb = '''C:\\'''\nc = '''\n# 关门\n'''\n"),
                ("Vue のテンプレートリテラル", "g7.vue", "const s = `\n// 关门\n`;\n"),
                ("Ruby のヒアドキュメント", "g8.rb",
                 "f(<<~A, <<-B)\n  # 关门\n  A\n# 关门\nB\nx = <<C\n  C\n# 关门\nC\n"),
                ("Vagrantfile のヒアドキュメント", "Vagrantfile",
                 "s = <<-SHELL\n  # 关门\nSHELL\n"),
                ("PHP のヒアドキュメント", "g9.php",
                 "$a = <<<EOT\n# 关门\n  EOT;\n$b = <<<'X'\n// 关门\nX;\n"),
                ("シェルの複数行の引用符", "h1.sh",
                 "x=\"\n# 关门\n\"\nawk '\n  # 关门\n'\ny=$'it\\'s\n# 关门\n'\n"),
                ("終端の語に引用符や記号", "h2.sh",
                 "cat <<\\EOF\n# 关门\nEOF\ncat <<\"A-B\"\n# 关门\nA-B\n"),
                ("$# の後のヒアドキュメント", "h3.sh",
                 "[ $# -eq 0 ] && cat <<A <<'B'\n# 关门\nA\n# 关门\nB\n"),
                ("SQL の \\ で終わる文字列", "h4.sql", "SELECT 'C:\\', '-- 关门';\n"),
                ("MySQL のエスケープ", "h5.sql", "SELECT 'it\\'s -- 关门', 'he\\'s';\n"),
                ("シェルの \\ で終わる文字列", "h6.sh", "f 'C:\\' '# 关门'\n")):
            unchanged(label, name, text)
        # 同じ構文の近くにある本物のコメントは、引き続き修正する
        for label, name, text in (
                ("シェル", "i1.sh",
                 "[ $# -eq 0 ] # 关门\nx=\"a\nb\" # 关门\n(a;#关门\n)\necho it\\'s # 关门\n"
                 "v=\"$(\n  # 关门\n  f \"b\"\n)\" # 关门\n"),
                ("シェルの閉じない引用符", "i2.sh", "echo it's # 关门\n# 关门\n"),
                ("YAML", "i3.yml", "a: 'C:\\' # 关门\n# 关门\n"),
                ("PHP", "i4.php", "# 关门\n// 关门\n"),
                ("TOML", "i5.toml", "a = 'C:\\' # 关门\nb = 1# 关门\n"),
                ("Ruby", "i6.rb", "a <<~A # 关门\nA\nb << C # 关门\n# 关门\n"),
                ("SQL", "i7.sql", "SELECT 'C:\\' -- 关门\n, 'it\\'s' -- 关门\n"),
                ("正規表現の `", "i8.js",
                 "a.split(/`/); // 关门\nif (!/[`'/]/.test(a)) {}\n/* 关门 */\n"),
                ("除算", "i9.js", "x = a / b; // 关门\ny = c\n  / d // 关门\n"),
                ("JSX の閉じない `", "j1.tsx", "<p>a ` b</p>\n// 关门\n<br /> // 关门\n")):
            check("コメントの修正: %s" % label, run(name, text, "--fix")[1],
                  text.replace("关门", "関門"))

        # --- Markdown / HTML の保護 ---
        for label, name, text in (
                ("リストの中のフェンス", "k1.md",
                 "1. あ\n\n    ```sh\n    关门\n    ```\n- ~~~\n  关门\n  ~~~\n"),
                ("引用の中のフェンス", "k2.md", "> ```\n> 关门\n> ```\n> > ```\n> > 关门\n"),
                ("参照形式のリンク先", "k3.md", "[r]: docs/关门.md\n[s]: <a 关门.md> \"x\"\n"),
                ("空白や括弧のあるリンク先", "k4.md", "[y](<a 关门.md>) [z](a_(b)关门.md)\n"),
                ("HTML の id と class", "k5.html",
                 '<a href="#关门">x</a><h2 id="关门" class=\'关门\'>あ</h2>\n')):
            unchanged(label, name, text)
        for label, name, text in (
                ("フェンスの後", "k6.md", "1. あ\n\n    ```\n    x\n    ```\n\n关门\n"),
                ("引用とともに終わるフェンス", "k7.md", "> ```\n> x\n\n关门\n"),
                ("リストとともに終わるフェンス", "k8.md", "- a\n\n      ```\n      x\n\n关门\n"),
                ("脚注", "k9.md", "[^1]: 关门です\n")):
            check(label, run(name, text, "--fix")[1], text.replace("关门", "関門"))

        # --- 翻訳ファイルのキーを書き換えず、値を見落とさない ---
        for name, text, expected in (
                ("m1.yml", "a: {x: 1, 关门: 关门}\nb: [{关门: 关门}, '关门': 1]\n",
                 "a: {x: 1, 关门: 関門}\nb: [{关门: 関門}, '关门': 1]\n"),
                ("m2.yml", "{a: it's, 关门: 关门}\nc: {\n  x: 1, 关门: 关门,\n  y: [关门]\n}\n"
                           "关门: 关门, d\n",
                 "{a: it's, 关门: 関門}\nc: {\n  x: 1, 关门: 関門,\n  y: [関門]\n}\n"
                 "关门: 関門, d\n"),
                ("m3.strings", '"a" = "关门=关门"; "关门" = "关门"; 关门 = "b";\n',
                 '"a" = "関門=関門"; "关门" = "関門"; 关门 = "b";\n'),
                ("m4.properties", "a=C:\\\\\n关门=x\nb=关门\\\\\\\n  关门\n关门=y\n",
                 "a=C:\\\\\n关门=x\nb=関門\\\\\\\n  関門\n关门=y\n"),
                ("m5.xliff", '<target\n  state="关门"\n>关门</target>\n<target\n/>\n'
                             "<source>关门</source><target id='1'>关门</target>\n",
                 '<target\n  state="关门"\n>関門</target>\n<target\n/>\n'
                 "<source>关门</source><target id='1'>関門</target>\n")):
            check("--l10n のキーと値 %s" % name,
                  run(name, text, "--l10n", "--fix", "--no-skip-zh")[1], expected)

        # --- 除外・エラーの判定 ---
        # 漢字だけの日本語の表を中国語文書と誤認しない。中国語の文書は除外する
        rows = "".join("%d,事務机,西澤\n" % n for n in range(12))
        check("かなのない日本語の表", run("n1.csv", rows + "关门\n")[0], 1)
        check("かなのない中国語文書", run("n2.txt", "关门时间说明请问" * 3 + "\n")[0], 0)

        def run_bytes(name, data, *flags):
            p = os.path.join(d, name)
            with open(p, "wb") as h:
                h.write(data)
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(list(flags) + [p])
            with open(p, "rb") as h:
                data = h.read()
            os.unlink(p)
            return code, data

        gbk = "关门说明".encode("gbk")
        check("GBK の中国語ファイル", run_bytes("README.zh-CN.md", gbk)[0], 0)
        check("UTF-8 でない文書", run_bytes("n3.md", gbk)[0], 2)
        check("--all の NUL のないバイナリ", run_bytes("n4.dat", gbk, "--all")[0], 0)
        big = b"\x00" * (1024 * 1024 + 1)
        check("--all の大きなバイナリ",
              run_bytes("n5.dat", big, "--all", "--max-size", "1")[0], 0)
        check("--all の大きなテキスト", run_bytes(
            "n6.dat", big.replace(b"\x00", b"a"), "--all", "--max-size", "1")[0], 2)
        # BOM の有無を変えない
        for bom in (b"", codecs.BOM_UTF8):
            check("--encoding utf-8-sig", run_bytes(
                "n7.md", bom + "关门\n".encode("utf-8"),
                "--encoding", "utf-8-sig", "--fix")[1],
                bom + "関門\n".encode("utf-8"))

        # 符号を2つ持つ字(∵ と 髙)は、同じ行を直しても元のバイト列を保つ
        nec, ibm = b"\xfa\x5b", b"\xee\xe0"
        double = nec + b"\x81\xe6" + ibm + b"\xfb\xfc"
        check("cp932 の重複符号", run_bytes(
            "v1.md", double + "、、の".encode("cp932") + nec + b"\r\n" + double,
            "--encoding", "cp932", "--fix")[1],
            double + "、の".encode("cp932") + nec + b"\r\n" + double)

        # cp932 の出力先でも JSON として読める
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding="cp932", errors="backslashreplace")
        out.write(_dump_json({"context": "café 关 𠮷"}, out))
        out.flush()
        check("cp932 の JSON", json.loads(raw.getvalue().decode("cp932")),
              {"context": "café 关 𠮷"})

        # --- 走査とバックアップ ---
        # バックアップを上書きせず、番号を付けて残す
        p = os.path.join(d, "bk.md")
        with open(p, "w", encoding="utf-8") as h:
            h.write("关门は後程\n")
        with contextlib.redirect_stdout(io.StringIO()):
            main(["--fix", "--backup", p])
            main(["--fix", "--fix-words", "--backup", p])
        contents = []
        for name in ("bk.md", "bk.md" + BACKUP_SUFFIX, "bk.md.1" + BACKUP_SUFFIX):
            with open(os.path.join(d, name), encoding="utf-8") as h:
                contents.append(h.read())
            os.unlink(os.path.join(d, name))
        check("2回目のバックアップ", contents,
              ["関門は後ほど\n", "关门は後程\n", "関門は後程\n"])

        # 相対パスの PATH 要素(カレントディレクトリ)にある git を使わない
        name = "git.exe" if os.name == "nt" else "git"
        bins = [os.path.join(d, x) for x in ("cwd", "bin")]
        for directory in bins:
            os.makedirs(directory)
            with open(os.path.join(directory, name), "w") as h:
                h.write("")
            os.chmod(os.path.join(directory, name), 0o755)
        env_path, cwd = os.environ.get("PATH"), os.getcwd()
        try:
            os.chdir(bins[0])
            os.environ["PATH"] = os.pathsep.join([".", "", bins[1]])
            check("git の検索", _find_git(), os.path.join(bins[1], name))
        finally:
            os.chdir(cwd)
            if env_path is None:
                del os.environ["PATH"]
            else:
                os.environ["PATH"] = env_path
        for directory in bins:
            shutil.rmtree(directory)

        if os.name == "posix":
            tree = os.path.join(d, "tree")
            os.makedirs(os.path.join(tree, "locked"))
            outside = os.path.join(d, "outside.md")
            for p in (outside, os.path.join(tree, "a.md")):
                with open(p, "w", encoding="utf-8") as h:
                    h.write("关门\n")
            # 走査では、リンク先と FIFO を開かない(FIFO を開くと終わらない)
            os.symlink(outside, os.path.join(tree, "link.md"))
            os.symlink("none", os.path.join(tree, "broken.md"))
            os.mkfifo(os.path.join(tree, "fifo.md"))
            # 既存のリンクをたどってバックアップを書かない
            os.symlink(outside, os.path.join(tree, "a.md" + BACKUP_SUFFIX))
            with contextlib.redirect_stdout(io.StringIO()):
                code = main(["--fix", "--backup", tree])
            contents = [code]
            for p in (os.path.join(tree, "a.md"), outside,
                      os.path.join(tree, "a.md.1" + BACKUP_SUFFIX)):
                with open(p, encoding="utf-8") as h:
                    contents.append(h.read())
            check("リンクと FIFO を含む走査", contents,
                  [1, "関門\n", "关门\n", "关门\n"])
            # 読めないディレクトリを、検出なしとして扱わない
            if os.geteuid() != 0:
                os.chmod(os.path.join(tree, "locked"), 0)
                try:
                    with contextlib.redirect_stdout(io.StringIO()) as buf, \
                            contextlib.redirect_stderr(io.StringIO()):
                        code = main(["--json", tree])
                finally:
                    os.chmod(os.path.join(tree, "locked"), 0o755)
                check("読めないディレクトリ",
                      (code, json.loads(buf.getvalue())["unreadable_paths"]),
                      (2, [os.path.join(tree, "locked")]))
            shutil.rmtree(tree)
            os.unlink(outside)

        # 長い1行の JSON・シェル・JS でも処理が終わる(2乗時間にならない)
        protected_spans(['{"k": "' + '\\"a\\": 1, ' * 100000 + '"}'], ".json")
        protected_spans(['"' + '\\"' * 300000], ".json")
        for text in ("{" * 300000, "{{" * 150000, "{a}" * 100000, "{{{" * 100000,
                     "%(" * 150000, "<x id=" * 50000, "{a{" * 100000):
            for ext in (".json", ".properties", ".ftl", ".xliff"):
                placeholder_spans(['"%s"' % text], {0: [(0, len(text) + 2)]}, ext)
        subtract_ranges([(n, n + 2) for n in range(0, 300000, 3)],
                        [(n, n + 1) for n in range(0, 300000, 3)])
        mask_strings(['f"{(' * 100000, 'f"{x}"' * 50000], EXT_LANG[".py"], ".py")
        for text in ("`${" * 100000, "`${)" * 80000, "`${`" * 80000,
                     "`${x}` " * 50000, "`\n${" * 50000, "`${)\n" * 50000):
            mask_strings(text.split("\n"), EXT_LANG[".js"], ".js")
            mask_strings(text.replace("`", '"').split("\n"), EXT_LANG[".kt"],
                         ".kt")
        for text in ("=%(" * 100000, "=%(\n" * 60000, "=/" * 150000, "a /b\n" * 60000,
                     "=%(#{" * 60000, "=%w(" * 80000):
            mask_strings(text.split("\n"), EXT_LANG[".rb"], ".rb")
        a = argparse.Namespace(fix_words=False, punct=False, width=False,
                               no_typos=False, ignore_chars=set())
        apply_spans("关" * 300000, [(n, n + 1) for n in range(0, 300000, 2)], a)
        mask_shell(["<<A '\\'"] * 20000 + ["\"$("] * 20000)
        mask_multiline_strings(["=/[" * 20000], EXT_LANG[".js"], {"`": True},
                               regex_literals=True)

        # --- 文字列の中身をコメントとして書き換えない ---
        for name, text in (
                ("w1.cs", 'a = @"C:\\" + "// 关";\nb = @"\n /* 关 */\n // 关 ""\n";\n'),
                ("w2.php", "<?php\n$a = '\n #1 关\n';\n$b = \"\n# 关 {$c[\"d\"]}\n\";\n"
                           "?>\n<h1>C# 关</h1> Don't\n<?php $d = '?>'; // か ?> 关\n"),
                ("w3.rb", "a = '\n# 关\n'\nb = \"\n# 关\n\"\nc = /\n ['#关]\n/x\n"
                          "__END__\n# 关\n"),
                ("w4.py", "a = r'\"b\\\nc\"', \"\"\"\n# 关\n\"\"\"\nb = \"can't #1 关\"\n"),
                ("w5.c", 'char *a = "b\\\n // 关\\\n";\n'),
                ("w6.sh", "echo \"${A:-\"b # 关\"}\" \"`date \"+%Y # 关\"`\"\n"),
                ("w7.ini", "lang = C#关\n"),
                ("w8.yml", "a: |\n  # 关\n\n  b\n- c: >-  # か\n    # 关\n")):
            unchanged("文字列の中身 " + name, name, text)
        for name, text in (
                ("x1.cs", 'a = @"C:\\"; // 关\n'),
                ("x2.php", "<?php // 关\n$a = '<?xml ?>'; // 关\n?>\n<p>Don't\n<?php # 关\n"),
                ("x3.rb", "a = $' # 关\nb = ?\" # 关\nc = d / e # 关\n"),
                ("x4.py", "a = 'b\\\nc' # 关\nb = \"can't\" # 关\n"),
                ("x5.sh", "a=\"${b:-\"c\"}\" # 关\nd=\"`e \"f\"`\" # 关\n"),
                ("x6.ini", "a = b # 关\n#关\n"),
                ("x7.yml", "a: |\n  b\n# 关\nc: d # 关\n")):
            check("文字列の後のコメント " + name, run(name, text, "--fix")[1],
                  text.replace("关", "関"))

        # --- 中国語と分かるファイルは書き換えない ---
        for sub in ("zh-CN", os.path.join("zh", "guide")):
            os.makedirs(os.path.join(d, sub))
            unchanged("中国語のディレクトリ", os.path.join(sub, "a.json"), '{"a": "关"}\n')
            shutil.rmtree(os.path.join(d, sub.split(os.sep)[0]))
        for name, text in (
                ("y1.po", 'msgid ""\nmsgstr ""\n"Language: zh_CN\\n"\n\nmsgid "か"\nmsgstr "关"\n'),
                ("y2.arb", '{"@@locale": "zh", "a": "关か"}\n'),
                ("y3.xliff", '<file target-language="zh-Hans">\n<source>か</source>'
                             "<target>关</target></file>\n")):
            unchanged("中国語の宣言 " + name, name, text, "--l10n")
        check("YAML の中国語の部分", run(
            "y4.yml", "ja:\n  a: 关\nzh-CN:\n  a: 关\nja2:\n  a: 关\n", "--l10n", "--fix")[1],
            "ja:\n  a: 関\nzh-CN:\n  a: 关\nja2:\n  a: 関\n")
        zh = "关门时间说明请问开东车"
        check("中点のある中国語文書", run("y5.txt", "约翰・史密斯" + zh + "\n")[0], 0)
        check("半角カナの表", run("y6.csv", "ﾔﾏﾀﾞ," + zh + "\n")[0], 1)
        check("钟は報告のみ", run("y7.md", "钟さん\n", "--fix")[1], "钟さん\n")

        # --- 翻訳ファイルのキーと複数行の値 ---
        for name, text, expected in (
                ("z1.yml", "e::关: 关\nC#关: 关\n:关: 关\na: |\n  关: 关\n",
                 "e::关: 関\nC#关: 関\n:关: 関\na: |\n  関: 関\n"),
                ("z2.strings", '/* " */ "a" = "か\n关{关} = 关"; "关" = "关";\n"关" = "关";\n',
                 '/* " */ "a" = "か\n関{关} = 関"; "关" = "関";\n"关" = "関";\n')):
            check("--l10n のキーと値 " + name, run(name, text, "--l10n", "--fix")[1], expected)

        # --- Markdown / HTML / URL ---
        for name, text, expected in (
                ("u1.md", "か `a\nb` と `关` 关\n- `c\n- 关 `关`\n",
                 "か `a\nb` と `关` 関\n- `c\n- 関 `关`\n"),
                ("u2.md", "[关 の](#关-の) [x](#ない关)\n\n## 关 の\n",
                 "[関 の](#関-の) [x](#ない关)\n\n## 関 の\n"),
                ("u3.md", "[か](#%E5%85%B3)\n\n# 关\n关\n", "[か](#%E5%85%B3)\n\n# 关\n関\n"),
                ("u4.html", '<style>\n.关{}\n</style><p class="关">关</p><script>f("关")</script>关\n',
                 '<style>\n.关{}\n</style><p class="关">関</p><script>f("关")</script>関\n'),
                ("u5.md", "（https://a.jp/关）关、https://a.jpを关\n| https://a.jp|关|\n",
                 "（https://a.jp/关）関、https://a.jpを関\n| https://a.jp|関|\n"),
                ("u6.csv", "か,https://a.jp/关,关\n", "か,https://a.jp/关,関\n")):
            check("保護範囲 " + name, run(name, text, "--fix")[1], expected)

        # 誤字が正字の一部でも、正しい語を書き換えない
        with open(words, "w", encoding="utf-8") as h:
            h.write('{"ユーザ": "ユーザー"}')
        for _ in range(2):
            check("正字の一部の誤字", run("u7.md", "ユーザーとユーザ\n", "--words", words,
                                          "--fix", "--fix-words")[1], "ユーザーとユーザー\n")
        TYPO_WORDS.pop("ユーザ", None)
        os.unlink(words)

        # UTF-16 は BOM で判定し、--encoding utf-16 でも UTF-8 のファイルを壊さない
        data = codecs.BOM_UTF16_LE + "关の\n".encode("utf-16-le")
        check("BOM による UTF-16 の判定", run_bytes("u8.md", data, "--fix"),
              (1, codecs.BOM_UTF16_LE + "関の\n".encode("utf-16-le")))
        data = b"let  isQuery = 1\n\n"
        check("--encoding utf-16 と UTF-8", run_bytes(
            "u9.txt", data, "--encoding", "utf-16", "--fix"), (0, data))

        # 走査の後に保存された変更を、上書きして失わない
        p = os.path.join(d, "edited.md")
        with open(p, "w", encoding="utf-8") as h:
            h.write("关\n追記\n")
        try:
            apply_fix(p, ["关\n"], ["関\n"], True, "utf-8")
            check("走査後の変更", "書き込んだ", "エラー")
        except OSError:
            pass
        with open(p, encoding="utf-8") as h:
            check("走査後の変更の保持", (h.read(), os.path.exists(p + BACKUP_SUFFIX)),
                  ("关\n追記\n", False))
        os.unlink(p)

        # --- 修正してよい部分だけを直す(期待値との比較) ---
        for label, name, text, expected, *flags in (
                ("Ruby の =begin の中の引用符", "k1.rb",
                 "=begin\nIt's <<EOS\n=end\nt = \"# 关\" # 关\n",
                 "=begin\nIt's <<EOS\n=end\nt = \"# 关\" # 関\n"),
                ("Ruby の除算と三項演算子", "k2.rb",
                 "n = total /size\nx = \"#1 关\" # 关\ny = z ?'a':'b' # 关\nw ?' # 关\n",
                 "n = total /size\nx = \"#1 关\" # 関\ny = z ?'a':'b' # 関\nw ?' # 関\n"),
                ("Rust のライフタイム", "k3.rs",
                 "const M: &'static str = \"a // 关\"; // 关\nlet c = '\"'; // 关\n",
                 "const M: &'static str = \"a // 关\"; // 関\nlet c = '\"'; // 関\n"),
                ("Lisp の quote", "k4.el", "(f \"a ; 关\" 'b) ; 关\n",
                 "(f \"a ; 关\" 'b) ; 関\n"),
                ("YAML の複数行の引用符", "k5.yml", "c: \"か\n  # 关\n  d\" # 关\n",
                 "c: \"か\n  # 关\n  d\" # 関\n"),
                ("YAML のブロックの字下げ指定", "k6.yml",
                 "a: |2\n      b\n  # 关\n--- |\n# 关\n...\n? |\n  # 关\nf: x # 关\n",
                 "a: |2\n      b\n  # 关\n--- |\n# 关\n...\n? |\n  # 关\nf: x # 関\n"),
                ("YAML の続きの行はキーではない", "k7.yml", "a: \"か\n  关键: 关\"\n",
                 "a: \"か\n  関鍵: 関\"\n", "--l10n"),
                ("YAML の入れ子の zh", "k8.yml",
                 "t:\n  zh: 关\n  ja: 关\nl:\n  zh-CN:\n  - 关\nm: {zh: 关, ja: 关}\n",
                 "t:\n  zh: 关\n  ja: 関\nl:\n  zh-CN:\n  - 关\nm: {zh: 关, ja: 関}\n",
                 "--l10n"),
                ("JSON の zh", "k9.json",
                 '{"ja": "关か", "zh": "关", "zh-CN": {"a": ["关"]}, "b": "关"}\n',
                 '{"ja": "関か", "zh": "关", "zh-CN": {"a": ["关"]}, "b": "関"}\n'),
                ("HTML の lang", "k10.html",
                 '<p>关か</p><div lang="zh">关<b lang="ja">关</b><br>关</div>关\n',
                 '<p>関か</p><div lang="zh">关<b lang="ja">関</b><br>关</div>関\n'),
                ("XLIFF の言語", "k11.xliff",
                 '<file original="a>b" target-language="zh"><target>关</target></file>'
                 '<file target-language="ja"><target>关か</target>'
                 '<target xml:lang="zh-CN">关</target></file>\n',
                 '<file original="a>b" target-language="zh"><target>关</target></file>'
                 '<file target-language="ja"><target>関か</target>'
                 '<target xml:lang="zh-CN">关</target></file>\n', "--l10n"),
                (".po の1行のヘッダー", "k12.po",
                 'msgid ""\nmsgstr "A: b\\nLanguage: zh_CN\\n"\n\nmsgid "か"\nmsgstr "关"\n',
                 'msgid ""\nmsgstr "A: b\\nLanguage: zh_CN\\n"\n\nmsgid "か"\nmsgstr "关"\n',
                 "--l10n"),
                ("HTML の属性", "k13.html",
                 "<a href=关.html data-k='关' onclick=\"f('关')\" title=\"关\">value=\"关\" か</a>\n",
                 "<a href=关.html data-k='关' onclick=\"f('关')\" title=\"関\">value=\"関\" か</a>\n"),
                ("かなを含む URL", "k14.md",
                 "https://a.jp/ガイド/关 <https://a.jp/ガイド关> https://a.jpを关/门\n",
                 "https://a.jp/ガイド/关 <https://a.jp/ガイド关> https://a.jpを関/門\n"),
                ("CSV の引用符の中の URL", "k15.csv",
                 "か,\"https://a.jp/a,关\",https://a.jp/a,关\n",
                 "か,\"https://a.jp/a,关\",https://a.jp/a,関\n"),
                ("JSON の参照", "k16.json",
                 '{"か": {"关": {"$ref": "#/defs/关"}}, "required": ["关"], "p": "a/关.js", "门": "门"}\n',
                 '{"か": {"关": {"$ref": "#/defs/关"}}, "required": ["关"], "p": "a/关.js", "门": "門"}\n'),
                ("reStructuredText のリンク先", "k17.rst",
                 "か关\n.. image:: 关.png\n.. toctree::\n\n   关/a\n\n`关 <关.html>`_ :doc:`关`\n",
                 "か関\n.. image:: 关.png\n.. toctree::\n\n   关/a\n\n`関 <关.html>`_ :doc:`关`\n"),
                ("AsciiDoc のリンク先", "k18.adoc", "か link:关.html[关] image::关.png[]\n",
                 "か link:关.html[関] image::关.png[]\n"),
                ("TeX のファイル名", "k19.tex", "か关 \\includegraphics[a]{关.png}\n",
                 "か関 \\includegraphics[a]{关.png}\n"),
                ("wiki リンク", "k20.md", "か关 [[关]] ![[关.png|关]]\n",
                 "か関 [[关]] ![[关.png|関]]\n"),
                ("引用とリストの見出し", "k21.md", "[か](#关) [き](#门)\n\n> # 关\n\n- # 门\n",
                 "[か](#関) [き](#門)\n\n> # 関\n\n- # 門\n"),
                ("複数行の見出しと ID", "k22.md", "[か](#关-门) [き](#开)\n\n关\n门\n===\n\n# 时 {#开}\n",
                 "[か](#関-門) [き](#開)\n\n関\n門\n===\n\n# 時 {#開}\n"),
                ("自分自身へのリンク", "k23.md", "[か](./k23.md#关) [き](b.md#关)\n\n# _关_\n",
                 "[か](./k23.md#関) [き](b.md#关)\n\n# _関_\n"),
                ("直せないリンクの見出し", "k24.md", "[か](#%E5%85%B3)\n\n> # 关\n",
                 "[か](#%E5%85%B3)\n\n> # 关\n"),
                ("引用の中の行をまたぐコード", "k25.md", "> か `a\n> b` と `关` 关\n",
                 "> か `a\n> b` と `关` 関\n"),
                ("Markdown の style", "k26.md", "<style>.关{}</style>\n`<script>` 关か\n",
                 "<style>.关{}</style>\n`<script>` 関か\n"),
                ("誤字ではない後程", "k27.md", "3日後程度、午後程なく。後程\n",
                 "3日後程度、午後程なく。後ほど\n", "--fix-words"),
                ("SCSS の url", "k28.scss", "a{b:url(//a.jp/关.png)} // 关\n",
                 "a{b:url(//a.jp/关.png)} // 関\n"),
                ("タグのない Blade", "k29.php", "@if(a)\n<p>C# 关</p>\n",
                 "@if(a)\n<p>C# 关</p>\n"),
                ("nginx のコメント", "k30.conf", "listen 80;#关\na C#关\n",
                 "listen 80;#関\na C#关\n")):
            check(label, run(name, text, "--fix", *flags)[1], expected)
            os.unlink(os.path.join(d, name))

        # --exclude は末尾の区切りやパスも受け付ける
        tree = os.path.join(d, "ex")
        for sub in ("docs/api", "src/api"):
            os.makedirs(os.path.join(tree, sub))
            with open(os.path.join(tree, sub, "a.md"), "w", encoding="utf-8") as h:
                h.write("关\n")
        for value, expected in (("docs/", ["src/api/a.md"]), ("./docs", ["src/api/a.md"]),
                                ("docs/api", ["src/api/a.md"]), ("api", []),
                                ("docs/api/a.md", ["src/api/a.md"]), ("a.md", [])):
            check("--exclude " + value,
                  [os.path.relpath(x, tree).replace(os.sep, "/")
                   for x in iter_files([tree], [value], [])], expected)
        with contextlib.redirect_stderr(io.StringIO()) as buf:
            found = list(iter_files([tree], ["docs/*"], []))
        check("--exclude の一致しない値", (len(found), "docs/*" in buf.getvalue()),
              (2, True))
        shutil.rmtree(tree)

        # 制御文字を端末にそのまま出さない
        p = os.path.join(d, "esc.md")
        with open(p, "w", encoding="utf-8") as h:
            h.write("\x1b[2K关\n")
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            main([p])
        check("制御文字の表示", ("\x1b" in buf.getvalue(), "\\x1b[2K" in buf.getvalue()),
              (False, True))
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            print_diff("a\x1b[2K.md", ["关\n"], ["関\n"])
        check("diff のファイル名の制御文字", "\x1b" in buf.getvalue(), False)
        os.unlink(p)

        # 書き込めないファイルがあっても、残りのファイルは修正する
        if os.name == "posix" and os.geteuid() != 0:
            ro = os.path.join(d, "ro")
            os.makedirs(ro)
            for p in (os.path.join(ro, "a.md"), os.path.join(d, "zz.md")):
                with open(p, "w", encoding="utf-8") as h:
                    h.write("关门\n")
            os.chmod(ro, 0o555)
            try:
                with contextlib.redirect_stdout(io.StringIO()), \
                        contextlib.redirect_stderr(io.StringIO()):
                    code = main(["--fix", ro, os.path.join(d, "zz.md")])
            finally:
                os.chmod(ro, 0o755)
            with open(os.path.join(d, "zz.md"), encoding="utf-8") as h:
                check("書き込み失敗後の継続", (code, h.read()), (2, "関門\n"))
            shutil.rmtree(ro)
            os.unlink(os.path.join(d, "zz.md"))

        # 長い行でも翻訳ファイルのキー判定が終わる
        locale_value_spans(["a" + " " * 300000], ".yml")
        locale_value_spans(["<target a" * 30000], ".xliff")

        # --max-size: 上限超過はエラー、上限の変更や 0(上限なし)で走査できる
        big = "关门\n" + "a" * (1024 * 1024)
        check("--max-size 超過", run("big.md", big, "--max-size", "1")[0], 2)
        check("--max-size 拡大", run("big.md", big, "--max-size", "2")[0], 1)
        check("--max-size 0", run("big.md", big, "--max-size", "0")[0], 1)
        check("既定の上限内", run("big.md", big)[0], 1)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                main(["--max-size", "-1", os.path.join(d, "big.md")])
            check("--max-size の負値", "受理された", "拒否")
        except SystemExit as ex:
            check("--max-size の負値", ex.code, 2)
        os.unlink(os.path.join(d, "big.md"))

        # 既存のバックアップは --all --fix でも書き換えない(元の内容を失わないため)
        bak = os.path.join(d, "x.md" + BACKUP_SUFFIX)
        with open(bak, "w", encoding="utf-8") as f:
            f.write("关门です\n")
        with contextlib.redirect_stdout(io.StringIO()):
            main(["--all", "--fix", d])
        with open(bak, encoding="utf-8") as f:
            if f.read() != "关门です\n":
                ok = False
                print("FAIL: バックアップが書き換えられた")

    ok = _selftest_gitignore() and ok

    print("selftest: %s" % ("OK" if ok else "FAILED"))
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# 6. main
# ---------------------------------------------------------------------------

def _max_size_arg(value):
    """--max-size の値(MB、0 以上の整数)を検証する。"""
    try:
        size = int(value)
    except ValueError:
        size = -1
    if size < 0:
        raise argparse.ArgumentTypeError("0 以上の整数(MB)を指定してください")
    return size


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="中国語系漢字(簡体字・繁体字)の誤用を検出・修正します")
    ap.add_argument("paths", nargs="*", help="走査対象のファイル/ディレクトリ")
    ap.add_argument("--fix", action="store_true", help="修正をファイルに適用する")
    ap.add_argument("--diff", action="store_true",
                    help="修正案を unified diff で表示")
    ap.add_argument("--backup", action="store_true",
                    help="--fix 時に <file>.bak-ja-kanji-lint を残す"
                         "(既存のものは上書きせず番号を付ける)")
    ap.add_argument("--json", action="store_true",
                    help="JSON で出力する(通知・diff は stderr に出す)")
    ap.add_argument("--punct", action="store_true",
                    help="中国語句読点(，→、)も対象にする")
    ap.add_argument("--fix-words", action="store_true",
                    help="誤字辞書(単語レベル)の修正も --fix で適用する")
    ap.add_argument("--width", action="store_true",
                    help="全角英数字・半角カナの検出/修正も行う")
    ap.add_argument("--no-typos", action="store_true",
                    help="誤字・重複記号・括弧不一致などの検出を無効化する"
                         "(中国語系漢字の検出のみ行う)")
    ap.add_argument("--words", metavar="JSON", default=None,
                    help="追加の誤字辞書 JSON({\"誤\": \"正\"} 形式)を読み込む")
    ap.add_argument("--include-strings", action="store_true",
                    help="コメントだけでなくコード行全体(文字列リテラル等)を走査")
    ap.add_argument("--all", action="store_true",
                    help="既知拡張子以外のテキストファイルも文書として走査")
    ap.add_argument("--no-skip-zh", action="store_true",
                    help="中国語文書の自動除外(ファイル名/かな判定)を無効化する")
    ap.add_argument("--ext", nargs="*", default=[],
                    help="追加で走査する拡張子 (例: --ext .tex .org)")
    ap.add_argument("--exclude", nargs="*", default=[],
                    help="除外するディレクトリやファイルの名前かパスを追加"
                         "(ワイルドカードは使えない)")
    ap.add_argument("--encoding", default="utf-8", help="入力エンコーディング"
                    "(書き戻しにも同じものを使う)")
    ap.add_argument("--l10n", action="store_true",
                    help="翻訳ファイル(.po .strings .xliff .properties .arb "
                         ".resx .ftl .yml など)の値を走査する")
    ap.add_argument("--ignore-chars", metavar="CHARS", default="",
                    help="検出・修正しない文字を並べて指定する"
                         "(例: --ignore-chars 學體)")
    ap.add_argument("--fail-on", metavar="KINDS", default=None,
                    help="終了コード 1 にする種別をカンマ区切りで指定する"
                         "(例: fix,suspicious。既定は全種別)")
    ap.add_argument("--max-size", metavar="MB", type=_max_size_arg,
                    default=DEFAULT_MAX_SIZE_MB,
                    help="走査するファイルサイズの上限(MB)。0 で上限なし"
                         "(既定: %d)" % DEFAULT_MAX_SIZE_MB)
    ap.add_argument("--no-gitignore", action="store_true",
                    help="Git の無視対象(.gitignore など)も走査する")
    ap.add_argument("--selftest", action="store_true",
                    help="内部テストを実行して終了")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if not args.paths:
        ap.error("走査対象のパスを指定してください")
    args.ignore_chars = set(args.ignore_chars)
    fail_kinds = set(KIND_LABEL)
    if args.fail_on is not None:
        fail_kinds = {k.strip() for k in args.fail_on.split(",") if k.strip()}
        unknown = sorted(fail_kinds - set(KIND_LABEL))
        if unknown or not fail_kinds:
            ap.error("--fail-on の種別が不正です: %s(指定可能: %s)"
                     % (",".join(unknown), ",".join(sorted(KIND_LABEL))))
    try:
        codecs.lookup(args.encoding)
    except LookupError:
        ap.error("不明なエンコーディング: %s" % args.encoding)

    for e in args.ext or []:
        e = e if e.startswith(".") else "." + e
        DOC_EXTS.add(e.lower())

    if args.words:
        with open(args.words, encoding="utf-8") as f:
            extra = json.load(f)
        if not isinstance(extra, dict):
            ap.error("--words は {\"誤字\": \"正字\"} 形式の JSON を指定してください")
        if any(not str(k) for k in extra):
            ap.error("--words に空のキーは指定できません")
        # null などを文字列にすると、本文を「None」に書き換えてしまう
        bad = [k for k, v in extra.items() if not isinstance(v, str)]
        if bad:
            ap.error("--words の正字は文字列で指定してください: %s" % bad[0])
        TYPO_WORDS.update(extra)

    scanner = FileScanner(args)
    results = []
    missing_paths = []
    unreadable_paths = []
    seen = set()
    for path in iter_files(args.paths, args.exclude, missing_paths,
                           use_gitignore=not args.no_gitignore,
                           unreadable=unreadable_paths):
        if path.endswith(BACKUP_SUFFIX):
            continue  # --all / --ext / パス直接指定でもバックアップは書き換えない
        # 同じファイルを2回処理すると、件数が重複し、--backup が修正後の内容で
        # 上書きされて元の内容を失う(例: 「docs docs/a.md」やシンボリックリンク)
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        guessed = False
        try:
            kind, lang = scanner.classify(path)
            if kind is None:
                if not args.all:
                    continue
                if os.path.splitext(path)[1].lower() in BINARY_EXTS:
                    continue  # --all でもバイナリ拡張子は除外
                kind, lang = "doc", None
                guessed = True
            findings, old, new, enc = scanner.scan(path, kind, lang)
            if not (args.fix or args.diff):
                # diff/fix に使わない行全体は保持しない(大規模ツリーで
                # メモリが積み上がるのを防ぐ)
                old = new = None
            results.append(Result(path, findings, old, new, None, enc, False))
        except SkipFile as ex:
            results.append(Result(path, [], None, None, str(ex), None, False))
        except BinaryFile as ex:
            # --all が拾った拡張子不明のファイルは、バイナリでもエラーにしない
            # (.DS_Store などが1つあるだけで終了コード 2 になるのを防ぐ)
            results.append(Result(path, [], None, None, str(ex), None,
                                  not guessed))
        except UnicodeDecodeError as ex:
            # NUL を含まないバイナリもあるため、--all が拾ったものはエラーにしない
            results.append(Result(path, [], None, None, str(ex), None,
                                  not guessed))
        except (IOError, LookupError) as ex:
            results.append(Result(path, [], None, None, str(ex), None, True))

    # 終了コード: 2=エラー(存在しないパス・読み取り不能ファイル) >
    #           1=検出あり > 0=検出なし。出力形式(--json 等)には依存しない。
    if missing_paths or unreadable_paths or any(r.fatal for r in results):
        exit_code = 2
    else:
        exit_code = 1 if any(f.kind in fail_kinds
                             for r in results for f in r.findings) else 0

    if args.json:
        data = {"files": [], "summary": {"files": 0}}
        for r in results:
            entry = {"path": r.path,
                     "findings": [f.to_dict() for f in r.findings]}
            if r.err:
                entry["error"] = r.err
            data["files"].append(entry)
            data["summary"]["files"] += 1
            for f in r.findings:
                data["summary"][f.kind] = data["summary"].get(f.kind, 0) + 1
        if missing_paths:
            data["missing_paths"] = missing_paths
        if unreadable_paths:
            data["unreadable_paths"] = unreadable_paths
        print(_dump_json(data, sys.stdout))
    else:
        print_report(results)

    # --diff / --fix の実処理。--json 時は stdout を JSON 専用に保つため
    # diff や backup 通知を stderr に出す。
    stream = sys.stderr if args.json else sys.stdout
    fixed_links = set()   # 修正済みの、ハードリンクのあるファイル
    for r in results:
        if not r.old or r.old == r.new:
            continue
        if args.diff:
            print_diff(r.path, r.old, r.new, stream)
        if args.fix:
            # 1ファイルの失敗で残りの修正を止めない
            try:
                info = os.stat(r.path)
                if info.st_nlink > 1:
                    if (info.st_dev, info.st_ino) in fixed_links:
                        continue   # 別の名前で修正した同じファイル
                apply_fix(r.path, r.old, r.new, args.backup, r.enc, stream)
                if info.st_nlink > 1:
                    fixed_links.add((info.st_dev, info.st_ino))
            except (OSError, UnicodeError) as ex:
                print("エラー: 修正を書き込めません: %s (%s)"
                      % (_printable(r.path), _printable(ex)),
                      file=sys.stderr)
                exit_code = 2

    return exit_code


if __name__ == "__main__":
    # cp932 などの出力先でも、表示できない字で処理全体を中断しない
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            _stream.reconfigure(errors="backslashreplace")
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except Exception as ex:  # 整形されていない例外はここで拾って exit 2
        print("エラー: %s" % _printable(ex), file=sys.stderr)
        sys.exit(2)
