# Famelack 直播频道订阅

频道名保留原文，只去掉末尾的内部技术标签。地区使用简体中文，标记地区限制的频道不再另开一组。

| 订阅 | 分组 |
| --- | --- |
| [全部频道（地区）](https://raw.githubusercontent.com/renmin8895533/famelack-channels-m3u/main/m3u/_all.m3u) | 国家或地区 |
| [全部频道（类型）](https://raw.githubusercontent.com/renmin8895533/famelack-channels-m3u/main/m3u/_by_type.m3u) | 如体育·足球、电影·动作冒险、新闻·国际与焦点 |
| [德语区](https://raw.githubusercontent.com/renmin8895533/famelack-channels-m3u/main/m3u/_dach.m3u) | 德国、奥地利、瑞士 |
| [塞内加尔](https://raw.githubusercontent.com/renmin8895533/famelack-channels-m3u/main/m3u/sn.m3u) | 单一地区示例 |

在播放器的直播订阅设置中填入所需链接并刷新。两份总表包含相同的频道，每个频道在同一份总表中只出现一次。大类沿用 Famelack 的分类，存在多个类型时优先采用更具体的一个。播放列表使用「大类·子类」作为单层分组名，适用于不支持多级菜单的播放器。

- 新闻区分「国际与焦点」「财经」「公共事务」，其余按频道所属地分组。
- 体育区分足球、篮球、赛车、格斗、球拍运动等，不能确认专项的进入「综合赛事」。
- 电影区分动作冒险、悬疑犯罪、惊悚恐怖、喜剧、经典等；主题不明时按所属地分组。
- 纪录片、少儿、音乐也有专题；大型的综合、娱乐、宗教及未分类组按来源地区拆分。地区分组过大时再按国家或频道名称首字母拆分。

细分只使用明确的频道名称和上游标签，不依据每一档节目内容分类。找不到依据时不猜测题材。

## 台标

- [台标手工配置](logos/index.json) 支持按 Famelack 频道 ID 绑定本仓库的授权图标，也支持指定来源明确的 HTTPS 图标。
- 没有手工配置时，按国家或地区与规范频道名匹配 [iptv-org 频道与台标索引](https://github.com/iptv-org/api/)。存在歧义就不自动填。外部台标地址可能更换或失效，缓存只保存链接，不复制图像。
- 两套第三方台标库均未提供足以确认逐图公开再分发的授权清单，因此未整库上传。可逐图核验的素材会记录来源与对应许可，例如通过 [Wikimedia Commons 核实的 WSB-TV 2 台标](https://commons.wikimedia.org/wiki/File:WSB-TV_2_logo.png)。台标仅用于识别频道，不表示与其有任何关联。

## 更新

[GitHub Actions](https://github.com/renmin8895533/famelack-channels-m3u/actions/workflows/m3u.yml) 每小时检查 Famelack 数据，每天单独刷新台标索引。手动运行时可选 `force` 强制重建。台标索引短时不可用时使用上次缓存。

频道数据源：[famelack/famelack-channels](https://github.com/famelack/famelack-channels)，见 [数据许可证](LICENSE-famelack-dataset)。本仓库不托管直播节目；是否能播放取决于原直播源、网络和地区限制。
