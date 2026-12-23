# 西玄工具（astrbot_plugin_west_meta）

AstrBot 西方历算、排盘与抽牌插件，版本 `v1.0.0`。本插件只运行代码内的确定性计算或随机抽牌，不调用大模型，不提供 AI 解读。各模块覆盖范围有别：西洋本命/行运/比较合盘是主要排盘功能；人类图和印度占星提供有限字段的基础盘；数字命理、雷诺曼和 Dreamspell 玛雅历按各自明确列出的单一体系计算。

## 功能与边界

| 命令 | 当前输出 | 定位与限制 |
| --- | --- | --- |
| `西玄星盘` | 本命轮盘图（黄道、宫位、行星、相位、上升/中天）+ 行星、宫头、宫位、逆行、主要相位文本 | 西洋本命计算；支持回归黄道、Lahiri/Fagan-Bradley 恒星黄道、Placidus/整宫等宫制及真/平均交点。命令接受 `hsys` 和 `zodiac`；当前未暴露交点参数 |
| `西玄行运` | 行运行星落入本命宫位、行运对本命主要相位 | 当前实现的行运盘字段；接受 `hsys` 和 `zodiac`，不是预测或解读服务 |
| `西玄合盘` | 两人本命资料及跨盘主要相位 | 比较盘，接受 `hsys` 和 `zodiac`；不等于组合盘、时空中点盘或关系解读 |
| `西玄人类图` | 类型、策略、权威、角色、定义、中心、通道、闸门/爻线 | **基础计算**：依据星体位置、闸门顺序和 36 通道映射；支持 `node=true|mean`，只含源码实现字段，不含完整人类图体系的解读与扩展报告 |
| `西玄数字命理` | 生命路径、表达/灵魂/人格等姓名数字、生日数及个人年/月/日 | 默认毕达哥拉斯字母表；支持毕达哥拉斯分段算法和迦勒底姓名字母表选项，不覆盖其他数字命理学派 |
| `西玄雷诺曼` | 随机抽牌，显示牌名、位置和正逆 | 36 张牌及 3/5/9 牌阵、十字、36 张大牌阵；只抽牌不解牌，牌位名称不代表个性化判断 |
| `西玄玛雅历` | Kin、主印记、银河音调、波符及关联印记 | 当前采用 Dreamspell 计数（代码注明 2012-12-21 = Kin 207、跳过 2 月 29 日）；不等同于所有传统玛雅历相关体系 |
| `西玄印度占星` | Lagna、Rasi、Nakshatra、Navamsa、Vimshottari 当前大运/小运 | **基础盘**：默认 Lahiri，可用 `ayanamsa=lahiri|raman|kp` 和 `node=true|mean`；不覆盖完整印度占星瑜伽/分盘/解读体系 |

## 命令与输入

```text
西玄帮助
西玄星盘 1990-01-01 12:00 北京
西玄行运 1990-01-01 12:00 北京 | 2025-01-01
西玄合盘 1990-01-01 12:00 北京 | 1992-05-05 08:30 上海
西玄人类图 1990-01-01 12:00 北京
西玄数字命理 1990-01-01 Zhang San
西玄数字命理 1990-01-01 Zhang San method=chaldean
西玄雷诺曼 3
西玄雷诺曼 十字
西玄雷诺曼 36
西玄玛雅历 1990-01-01
西玄印度占星 1990-01-01 12:00 北京 | 2025-01-01
```

- 日期可用 `1990-01-01`、`1990/1/1`、`1990年1月1日`、`19900101`、`1990 1 1` 等格式；解析器还接受 `D/M/YYYY` 和 `M/D/YYYY`。有歧义时按日/月/年解释并提示。年份支持范围为 1800–2200。
- 时间可用 `12:00`、`12点30分`、`1200`、`12`（单独小时）、`上午8点半`、`中午12点`、`下午3点半`、`3:20 PM`；出生时间省略时按当地 12:00，并提示上升/宫位精度限制。
- 时区可写 IANA 名称（如 `Asia/Shanghai`）、`UTC+8`、`+08:00` 等；省略时依城市或默认为 `Asia/Shanghai`。遇到夏令时不存在/歧义的本地时间需改用明确 UTC 偏移。
- 地点支持全国地级市/县级市/县城及世界主要城市，可写 `吉安`、`江西吉安`、`吉安市`、`江西省吉安市`，也支持省略分隔的 `1990年1月1日12点吉安`。离线库覆盖约 3.7 万条 GeoNames 城市；未收录的地名会尝试 Open-Meteo 地理编码，仍失败时返回明确提示。
- 坐标可直接写 `27.1 114.9`、`27.1,114.9`、`27.1N 114.9E`、`N27.1 E114.9`、`北纬27.1 东经114.9`、`经度114.9 纬度27.1`（顺序写反会自动纠正），也支持 `lat= lon=`。出生地点和时区都省略时使用北京坐标及 `Asia/Shanghai`，结果会提示默认值。
- 结尾的 `男/女`、开头的 `出生在/出生于/在` 等自然写法会自动忽略；不要求输入斜杠、冒号或竖线。
- 可使用 `date=`、`time=`、`tz=`、`city=`、`lat=`、`lon=`、`name=` 参数形式。未列出的键会报错。姓名主要用于数字命理；其字母数字计算依赖所选字母表，其他语言/字符可能不产生姓名数字。
- 行运目标日期可省略时取当前时刻；只给日期时按 12:00。合盘两人资料用 `|`、`;` 或 `；` 分隔，也可连续输入两段出生资料。
- 雷诺曼牌阵接受 `3`、`5`、`9`、`十字`、`36`（及源码定义的对应别名），省略时默认为 3 张。抽牌结果随机。
- 星盘、行运、合盘接受 `hsys=P|K|O|W|E|R|C` 和 `zodiac=tropical|lahiri|fagan`，默认 `P` 与 `tropical`。宫制字母对应 Placidus、Koch、Porphyry、Whole Sign、Equal、Regiomontanus、Campanus。
- 人类图接受 `node=true|mean`，默认 `true`。
- 数字命理接受 `method=sum|parts|chaldean`；默认 `sum`。
- 玛雅历接受 `system=dreamspell|gmt283|gmt285`；默认 `dreamspell`，可切换源码实现的相关计数口径。
- 印度占星接受 `ayanamsa=lahiri|raman|kp` 和 `node=true|mean`；默认 `lahiri` 与 `true`。

口径参数写在对应命令参数中，例如：

```text
西玄星盘 1990年1月1日 12点 北京 宫制=W 黄道=lahiri
西玄人类图 1990年1月1日 12点 北京 交点=mean
西玄数字命理 1990年1月1日 Zhang San 算法=chaldean
西玄玛雅历 1990年1月1日 系统=gmt283
西玄印度占星 1990年1月1日 12点 北京 岁差=kp 交点=mean
```

未知或不适用于该命令的键会报错。

## QQ 图片与按钮

可渲染的复杂排盘优先发送图片卡片；西玄星盘卡片会把本命轮盘 SVG 直接嵌入卡片顶部（渲染失败时自动回退为无轮盘的排盘卡片），图片渲染不可用时回退到文本。QQ 支持内联键盘的平台会提供“星盘、行运、合盘、人类图、印度盘、帮助”按钮；输入类按钮会把命令填入输入框，用户仍需补齐资料并发送。按钮失败或平台不支持时发送文本。文本按行拆分，每段最多约 3400 字符。临时卡片文件在发送后约 5 分钟安排清理。

## 输入纠错与隐私

输入解析会规范全半角字符并尝试识别日期、时间、城市、时区和坐标；可纠正明显月日倒置，并对有歧义的日/月/年格式给出提示。无效日期、未知城市、未知键或不支持的时区会返回错误和用法。解析器不会保证推断所有含糊地点或资料。

星盘、行运、合盘、人类图、数字命理、玛雅历和印度占星结果卡片可能显示出生日期/时间、地点/坐标或姓名；这些卡片命令在群聊中会附加隐私提醒。雷诺曼不要求出生资料，也不附加该提醒。仍建议避免在群聊发送个人信息并优先私聊使用。插件不调用大模型，但命令仍通过 AstrBot 当前聊天平台传输。

结果仅供娱乐与自我探索参考，不构成医疗、法律、财务等专业建议。

## 参考与致谢

下列项目用于计算思路、字段或结构对照。参考不等于本插件复用了其全部代码/功能，也不将参考项目视为本插件的直接依赖。版本和星数为查阅时的仓库记录，星数会变化。

- [pyswisseph](https://github.com/astrorigin/pyswisseph) **v2.10.03.2**，约 **80+ stars**，AGPL-3.0；其底层 Swiss Ephemeris 另有 Astrodienst 专业授权选项。本插件实际依赖 `pyswisseph>=2.10.0`，用于行星、宫位等天文历算。部署或再分发时请按实际依赖及使用方式核对许可证义务。
- [g-battaglia/kerykeion](https://github.com/g-battaglia/kerykeion) **v6.1.1**，约 **700+ stars**，公开默认许可为 AGPL-3.0（项目另说明商业授权安排）：西洋本命盘、行运、合盘字段和流程参考；本插件未将其列为运行依赖。
- [flatangle/flatlib](https://github.com/flatangle/flatlib) **v0.2.3**，约 **397 stars**，MIT；上游已归档且停止维护：古典占星数据结构参考。
- [dturkuler/humandesign_api](https://github.com/dturkuler/humandesign_api)、[geodetheseeker/human-design-py](https://github.com/geodetheseeker/human-design-py)、[nikolamilenkovic/openhumandesign-library](https://github.com/nikolamilenkovic/openhumandesign-library)：人类图闸门/通道体系参考；各仓库许可状态不同，使用其代码前应分别核对。此插件的人类图模块按自身代码实现基础计算。
- [chethandvg/vedic-astrology-toolkit](https://github.com/chethandvg/vedic-astrology-toolkit)、[northtara/jyotishganit](https://github.com/northtara/jyotishganit)：印度占星字段与计算流程参考；本插件目前只提供基础字段。
- [compuuteio/numerology](https://github.com/compuuteio/numerology)：毕达哥拉斯数字命理思路参考。
- [look-fate/tarot-lab](https://github.com/look-fate/tarot-lab)：牌库数据组织参考；本插件提供雷诺曼，不包含塔罗牌阵实现。
- [GeoNames](https://www.geonames.org/)（CC BY 4.0）：`cities.tsv.gz` 城市坐标库由 GeoNames `CN` 与 `cities15000` 数据整理，覆盖全国地级/县级行政中心及世界主要城市。
- [Open-Meteo Geocoding](https://open-meteo.com/en/docs/geocoding-api)：离线库未收录地名时的在线兜底（无需密钥，结果本地缓存）。
- [locoda/in-the-cards-lenormand-skill](https://github.com/locoda/in-the-cards-lenormand-skill)（MIT）：Geometric Silence 36 张雷诺曼牌面（SVG 转 PNG 后随插件提供）。
- [Brhiza/sydf](https://github.com/Brhiza/sydf)：雷诺曼二次元主题牌面 `gpt`、`lan-yu`、`claude`（非商业二次创作，仅限非商业使用；角色原设与授权见该仓库说明）。

## 依赖

```text
pyswisseph>=2.10.0
```
