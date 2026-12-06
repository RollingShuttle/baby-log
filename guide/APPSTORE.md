# 上架 App Store：一步一步

写于 2026 年 12 月 6 日，依据 Apple 当时的官方页面（App Store Connect 帮助、审核指南 2026-10-16 版、
截图规格、年龄分级说明）。App Store Connect 的界面会变：如果某个按钮名字和这里不一样，以屏幕为准。
英文方框里的文字可以直接复制粘贴。

---

## 第 0 步：先出一个新版本（必须）

审核指南 5.1.1(i) 要求 App **里面**也能打开隐私政策。新代码已经在 iPhone 的
**设置 → 关于** 里加了"隐私政策""帮助与支持"和版本号（提交 499f1d9）。所以 TestFlight 上现有的那个
版本不能拿去提交，要先上传一个新版本：

1. 把电脑上的新提交推送到 GitHub（让我推送，或双击 `push.bat`）。
2. Mac 上运行 `update-mac.command`，在 Xcode 里编译运行一次，看一下 设置 → 关于 能打开两个网页。
3. 顺便按下面第 5 步在模拟器里截图（截图要用模拟器，不要用 TestFlight 装的版本——TestFlight 版的
   状态栏会出现"◀ TestFlight"，有人因此被拒）。
4. Product → Archive → Distribute App → App Store Connect，照常上传。

**截图用的假数据：** 模拟器里打开 App → 选择文件夹时选 **"我的 iPhone"（On My iPhone）** 里新建的
文件夹 → 起一个假名字（比如 Mia，出生日期设在 6 周前）→ 随手记几天的喂奶、尿布、体重。
**绝对不要用 Yisen 的名字、生日或照片。** 这一步也顺便验证了：没有 iCloud 的手机（审核员的手机可能
就是这样）选"我的 iPhone"也能用。如果不能用，先告诉我再提交。

---

## 第 1 步：协议（Business → Agreements）

免费 App 不需要付费协议（Paid Apps Agreement），也不用填税务和银行。只要用账户持有人登录，
看 **Business → Agreements** 里有没有待接受的新协议，有就接受。

**欧盟 DSA 商家身份**（第一次提交新 App 时一定会问）：
Business → Agreements → Compliance → Digital Services Act → Complete Compliance Requirements →
选 **This is not a trader account**（不是商家）→ Done。

- 免费、没有内购、没有广告、个人开发者，符合 Apple 对"非商家"的描述。
- 选这个，欧盟页面上不会公开你的任何信息，App 照样在欧盟 27 国上架。
- 以后要收费或成立公司，再改成商家（那时要公开地址或邮政信箱、电话和邮箱）。
- 这是 Apple 的说明，不是法律意见；最终由你自己决定。

---

## 第 2 步：App 信息（General → App Information）

| 栏目 | 填什么 |
| --- | --- |
| **Name（名称）** | 把 `BabyLogRS` 改掉。先试 `Baby Log`；大概率被占用，再试 `Baby Log: Feed & Diaper Diary`（29 字符）或 `Baby Log – Family Folder`（24）。**提交审核后到下个版本才能再改**，提交前定好。 |
| **Subtitle（副标题，≤30）** | `Feeds & diapers, shared` |
| **Primary Category（主分类）** | **Lifestyle**（Apple 把 parenting 归在这里）。 |
| **Secondary Category（副分类）** | 留空最简单。想选 **Health & Fitness** 也可以，但必须多做一步：General → **App Compliance** → Regulated Medical Devices → Declare Regulated Medical Device → **No** → Save。**不要选 Medical。** |
| **Content Rights（内容版权）** | 选"包含第三方内容"（Yes），并确认有权使用：体重曲线用的是国家标准 WS/T 423—2022 的公开数据，App 里已注明出处。 |
| **Age Rating（年龄分级）** | 见第 3 步。 |

**加中文：** 右上角语言菜单 → 添加 **Chinese (Simplified)**，主语言保持 English (U.S.)。中文名称
可以用 `宝宝日志`（被占用就用 `宝宝日志：喂奶尿布记录`），中文副标题：

```
喂奶、尿布、成长，与家人共享
```

---

## 第 3 步：年龄分级（App Information → Age Ratings → Set Up Age Ratings）

| 部分 | 怎么答 |
| --- | --- |
| In-App Controls（家长控制、年龄验证） | 都不勾 |
| Capabilities：Unrestricted Web Access | **No**（隐私政策链接是跳到 Safari 打开的，不是 App 内浏览器） |
| User-Generated Content / Social Media / Messaging and Chat / Advertising / Shared Location | 全部 **No**（共享一个文件夹给家人不算公开发布内容；共享的是文件夹，不是位置） |
| Mature Themes、Sexuality or Nudity、Violence、Chance-Based Activities、Dating and Relationships | 全部 **None / No** |
| **Medical or Treatment Information** | **None**（不做诊断、不给治疗建议；**千万别选 Frequent**，会变成 16+ 还要做医疗器械声明） |
| **Health or Wellness Topics** | **Yes**（记录奶量、抬头时间，接近 Apple 举的"热量记录"例子；同类 App 都这样答） |
| Age Categories and Override | **Not Applicable**。**不要勾 Made for Kids**——用户是家长不是孩子，而且勾了以后永远改不回来。 |
| Age Suitability URL | 留空 |

结果应该是 **9+**（因为 Health or Wellness = Yes）。家长用的 App 显示 9+ 没有任何影响。

---

## 第 4 步：价格与销售范围（Pricing and Availability）

1. **Price**：基准国家选 United States (USD)，价格选最上面的免费（0.00）→ Next → Confirm。
2. **Availability**：选 **Specific Countries or Regions** → 全选 → **取消勾选 China mainland（中国大陆）**
   → 勾上"以后新增的国家自动上架" → Confirm。
   - 中国大陆上架需要工信部 ICP 备案，美国的个人开发者实际上办不了。不勾大陆不影响审核和其他地区。
   - 香港、澳门、台湾是单独的区，可以保留。用美区 Apple ID 的中文用户照样能下载。
3. **Mac（Apple 芯片）和 Apple Vision Pro**：取消"在 Mac / Vision Pro 上提供"。没有在那些设备上测试过，
   文件夹和手表的流程也不适用。

---

## 第 5 步：App 隐私（App Privacy）

1. **Privacy Policy URL**：

   ```
   https://rollingshuttle.github.io/babylog-support/privacy
   ```

   中文语言下也填同一个（那页本身是中英双语）。User Privacy Choices URL 留空。
2. **Get Started** → 选 **No, we do not collect data from this app** → Save。
3. 点 **Publish**（发布），弹窗里再点一次 Publish。不发布的话这一项一直算没填。

---

## 第 6 步：版本页（iOS App → 1.0 Prepare for Submission）

### 截图

| 设备 | 模拟器 | 尺寸 | 数量 |
| --- | --- | --- | --- |
| **iPhone（必填）** | iPhone 17 Pro | 1206 × 2622 竖屏 | 3–6 张 |
| iPhone 大屏（建议也传） | iPhone 17 Pro Max | 1320 × 2868 竖屏 | 同上 |
| **Apple Watch（必填，因为带了手表 App）** | Apple Watch Series 11 (46mm)，和 iPhone 模拟器配对 | 416 × 496 | 1–3 张 |

- 模拟器里按 ⌘S 存截图。建议拍：今天页、喂奶记录页、一键尿布后的提示、趋势页、体重曲线（**露出
  "仅供参考"那句**）、设置里的存储说明。手表拍摘要页和一个记录按钮。
- 英文界面拍一套，中文界面（设置 → 语言 → 中文）再拍一套，分别传到 English 和 Chinese (Simplified) 下。
  只传英文的话，中文用户看到的是英文截图。
- 截图里不要出现任何奶粉品牌名（可以先在 App 里把配方奶名称改成通用的"配方奶"再拍）。
- 不需要 iPad 截图（App 只支持 iPhone）。但如果关联了版本以后，页面上 iPad 13 英寸显示"必填"，
  就用 iPad Pro 13 英寸模拟器补 2064 × 2752 的截图。
- 不要用 TestFlight 装的版本截图；App 预览视频（App Previews）可以不做。

### 文字（英文版）

**Promotional Text**（≤170）：

```
Log a feed or a diaper in one tap and share one log between two iPhones through your own iCloud Drive folder. No account, no ads, no tracking.
```

**Description**：

```
Baby Log is a simple, private log for a newborn's day, made for two parents sharing the work.

Log bottle feeds, wet and dirty diapers, spit-ups, tummy time, sun time, weight, length, head size and notes. Today shows the day at a glance, and Trends shows the patterns.

ONE LOG, TWO PHONES
Every entry is saved as a small file in a folder you choose in the Files app. Put the folder in iCloud Drive and share it with your partner, and both iPhones keep the same log. No account, no sign-up, no server.

QUICK AT 3 AM
• One tap for a diaper, with Undo
• Quick amounts for bottles, and what was made and left over
• Apple Watch buttons and a complication
• Siri and Shortcuts: "Log a feed in Baby Log"

SEE THE PATTERNS
• Milk per day, feeds and diapers per day, and the 24-hour rhythm
• A weight-for-age chart with percentiles from China's national growth standard WS/T 423—2022. For reference only; it does not replace your doctor's assessment.

PRIVATE BY DESIGN
Baby Log collects nothing: no ads, no analytics, no tracking. Your log stays in your own folder, and the developer never sees it.

In English and Simplified Chinese.
```

**Keywords**（≤100 字节，逗号分隔、不加空格；名称里已有的词不用再写）：

```
newborn,infant,tracker,bottle,formula,feeding,diaper,nappy,growth,percentile,tummy time,parent
```

### 文字（中文版，在 Chinese (Simplified) 下填）

**宣传文本**：

```
一键记录喂奶和换尿布；记录存在你自己的 iCloud 云盘文件夹里，两部 iPhone 共享同一份日志。无需账号，没有广告，不做追踪。
```

**描述**：

```
宝宝日志是一个简单、私密的新生儿日常记录 App，适合两位家长一起记。

记录瓶喂、尿湿和便便、溢奶、抬头、晒太阳、体重、身长、头围和备注。"今天"页一眼看清当天情况，"趋势"页看出规律。

一份日志，两部手机
每条记录都以小文件的形式存在你在"文件"App 里选择的文件夹中。把文件夹放在 iCloud 云盘并共享给家人，两部 iPhone 就记录同一份日志。无需账号，无需注册，没有服务器。

半夜三点也好用
• 一键记录尿布，可撤销
• 常用奶量一点即记，也能记冲了多少、剩了多少
• Apple Watch 上的按钮和表盘组件
• Siri 和快捷指令

看出规律
• 每天奶量、每天喂奶和尿布次数、24 小时作息
• 年龄别体重曲线和百分位，依据国家标准《7 岁以下儿童生长标准》（WS/T 423—2022）。仅供参考，不能代替医生的评估。

隐私优先
宝宝日志不收集任何数据：没有广告，没有统计，不做追踪。记录只在你自己的文件夹里，开发者看不到。

支持简体中文和英文。
```

**关键词**（每个汉字占 3 字节，这串是 94 字节）：

```
新生儿,婴儿,喂奶,奶瓶,配方奶,尿布,换尿布,成长曲线,百分位,抬头,记录
```

### 两种语言都要填的

| 栏目 | 填什么 |
| --- | --- |
| **Support URL** | `https://rollingshuttle.github.io/babylog-support/` |
| Marketing URL | 留空 |
| **Copyright** | `2026 你的法定英文姓名`（个人账号在商店里显示的开发者就是你的法定姓名，App 名字改不了这个） |
| Version | 1.0 |

### 构建版本（Build）

点 **+** → 选第 0 步上传的新版本（带 设置 → 关于 的那个）。手表 App 和表盘组件都在里面。
Info.plist 已声明不使用加密，不应该再出现出口合规的问题；如果还是问，选"只使用操作系统自带的加密"。

### 审核信息（App Review Information）

- **Sign-in required**：不勾。
- **Contact**：你的姓名、电话（`+1` 开头）、邮箱。这里只有 Apple 能看到，用你自己的邮箱没问题。
- **Notes**（用英文写，原样粘贴）：

```
Baby Log is a free log for parents of a newborn: bottle feeds, diapers, spit-ups, tummy and sun time, weight/length/head, and notes, with daily trends and a weight-for-age chart. There is no account, no server, no ads, no analytics and no third-party SDKs. The app makes no network calls of its own and does not use HealthKit, CloudKit or an iCloud container.

HOW TO TEST
1. Launch the app and tap "Choose an iCloud folder". Any folder works: in the system folder picker, create a new folder in iCloud Drive or in "On My iPhone" and tap Open. iCloud Drive is only needed to share the log between two phones.
2. The folder is empty, so the app asks "Who is this log for?". Enter any name and birth date and tap "Start logging".
3. On Today, tap the feed and diaper buttons to log entries. Trends shows the charts.
4. Settings > About links to the privacy policy and the help page.

DATA
Every entry is a small JSON file written only into the folder the user picked with the system folder picker. The developer never receives any data. Nothing is shared unless the user shares that folder in the Files app.

APPLE WATCH
The watch app shows a summary sent by the iPhone and has buttons to log a feed or a diaper. Open the iPhone app once with the watch paired.

GROWTH CHART
The weight-for-age chart uses China's national standard WS/T 423-2022 (National Health Commission), weight for age, 0 to 81 months. It is labelled "For reference only; it does not replace your doctor's assessment."
```

### 发布方式（App Store Version Release）

选 **Manually release this version**（手动发布）：审核通过后由你点发布。第一个版本没有分阶段发布这个选项。

---

## 第 7 步：提交

所有栏目填好后，版本页右上角 **Add for Review** → **Submit for Review**（提交审核）。
如果某项没填，它会列出来，补上再提交。

状态会变成 Waiting for Review → In Review → **Pending Developer Release**（等你手动发布）。
通常一两天内有结果。

**如果被拒：** 在 App Store Connect 的消息里看原因，把原文发给我。最可能被问到的是：
- 审核员没 iCloud，用不了：回复说"我的 iPhone"文件夹也能用（审核备注里已写）。
- 5.1.1(ix)（个人开发者做健康类 App）：回复说这只是家长的私人记录，不提供医疗服务，开发者收不到任何数据。
- 5.1.3(ii)（健康信息存在 iCloud）：回复说 App 没有用 iCloud 容器或 CloudKit，文件只写进用户自己选的
  文件夹，可以是"我的 iPhone"。

---

## 第 8 步：通过以后

1. 版本页点 **Release This Version**，几小时内在 App Store 能搜到。
2. **两部手机从 TestFlight 换到正式版：** 在 App Store 搜到后点"获取"，正式版会替换 TestFlight 版
   （Bundle ID 一样）。记录都在 iCloud 文件夹里，不会丢；如果 App 要求重新选文件夹，选原来那个就行。
   **先在你自己的手机上试**，没问题再换太太的。
3. 以后更新：Mac 上的流程不变（Archive → 上传），然后在 App Store Connect 新建版本（比如 1.1），
   选新的构建版本，写"新功能"，提交审核。

## 以后要留意的

- **2027 年 1 月 12 日前**：年龄分级问卷的新问题（Shared Location、Dating and Relationships）所有 App
  都要答——这次提交时一并答了（都是 No）就没事。
- **2027 年 4 月起**：提交更新可能还要 iPhone Duo（折叠屏）截图，到时候用模拟器补拍。
- **美国几个州的年龄验证法**（德州、犹他、路易斯安那，加州 2027 年 1 月 1 日起）：App Store Connect 里
  没有要填的，不影响审核；Apple 负责下载时的年龄确认。以后大改版前再看一眼。
- TestFlight 版本 90 天过期；上架以后家里人用正式版，就不用管这个了。
