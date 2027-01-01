# 批次 AI 補充題審題報告：batch-20270101-english-topup

- **產出日期**：2027-01-01
- **Batch Token**：`batch20270101englishtopup`
- **模式**：正式發布候選
- **Spec / Pipeline 版本**：1.0.0 / 1.0.0

## 統計摘要

| 項目 | 數值 |
|---|---|
| 總處理題數 | 2 |
| 通過（passed） | 2 |
| 攔截（flagged） | 0 |
| 失敗（error） | 0 |
| 預去重淘汰（dedup_rejected） | 0 |
| 可疑率（(flagged+error)/evaluated） | 0.00% |
| Token 用量（in / out） | 5122 / 14678 |
| 累計費用 | $0.0246 USD |

## 通過題目明細（共 2 題）

### `ai-english-batch20270101englishtopup-1`（english / 3-Ⅳ-16）

- **章節 / 知識點**：`english:reading-comprehension` / 主旨、細節與事實／意見推論 (`english:reading-comprehension:main-idea-inference`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `B`｜Pass 2 = `B`｜agreed = `true`

**題幹**

**Cleaning Up Sunshine Beach**

Last Saturday, I joined the beach cleanup activity held by my school. Before the activity, I thought picking up trash under the hot sun for three hours would be boring. However, when I saw the dirty beach slowly become clean and beautiful again, I felt proud of our work. A tourist even stopped and took pictures of us. Now I understand why Ms. Lin, our science teacher, always says, "Small actions can change the world." I have already signed up for next month's cleanup, and I will ask my little brother to join me.

What can we infer about the writer?

**選項**

- (A) The writer thought the beach was beautiful before the cleanup.
- (B) The writer enjoyed the cleanup more than expected.
- (C) The writer often cleans the beach with Ms. Lin.
- (D) The writer's little brother joined the cleanup last Saturday.

**Pass 1 正解與解析**

文中作者原本以為「頂著大太陽撿三小時垃圾會很無聊」（would be boring），但實際看到骯髒的沙灘慢慢變得乾淨美麗後，感到「以我們的工作為榮」（felt proud of our work）。由這前後對比可做出合理推論：這次淨灘帶給作者的收穫與樂趣超出原先預期，故選 (B)。
- (A) 與原文相矛盾：文中寫沙灘原本是 dirty（髒亂的），是淨灘後才變得 clean and beautiful，並非淨灘前就很美麗。
- (C) 過度推演：Ms. Lin 只是作者引用其名言的科學老師，文中並未提及作者常與她一起淨灘。
- (D) 時序錯誤：作者說已報名「下個月」的淨灘並將邀弟弟同行，可推知上週六弟弟並未參加活動。

**Pass 2 盲解理由**

作者原以為在烈日下撿三小時垃圾會很無聊，但看到海灘變乾淨美麗後感到驕傲，甚至報名下個月活動，可推論實際感受比預期好，即比預期更享受淨灘。選項A錯在弟弟是下個月才要被邀請參加；選項B與原文「骯髒海灘變乾淨」矛盾；選項D文中僅提及林老師的名言，並未說常與她一起淨灘。

**anchorQuote 原文對照**

> 閱讀圖表與多段文章時先掃讀標題與問題關鍵字定位資訊，區分原文明確陳述、合理推論與過度推演的干擾選項。

---

### `ai-english-batch20270101englishtopup-2`（english / 3-Ⅳ-9）

- **章節 / 知識點**：`english:reading-comprehension` / 主旨、細節與事實／意見推論 (`english:reading-comprehension:main-idea-inference`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `B`｜Pass 2 = `B`｜agreed = `true`

**題幹**

*The Missing Kite*

Ken had waited for the kite festival for months. On the big day, he arrived at the park early with Wind Dancer, the kite he had spent two weeks making. He hoped to win the prize for the longest flight.

When Ken got there, the sky was already full of colorful kites. He found a quiet spot, ran across the grass, and let Wind Dancer rise. At first, everything went well. Then a strong wind pulled the string out of his hands, and Wind Dancer disappeared behind the trees. Ken searched everywhere but could not find it. He sat on the grass, feeling like crying.

Just then, an old man walked toward him with a kite in his hands. "This landed in my garden this morning," the man said. "I saw your name and phone number on it, so I came to look for you." Ken jumped up with joy and thanked the old man. Although he did not win any prize that day, he fixed the broken string and flew Wind Dancer happily until the sun went down.

What is the story mainly about?

**選項**

- (A) How Ken won the prize with the kite he made for the festival.
- (B) How Ken got his lost kite back and enjoyed the festival.
- (C) Why Ken felt too sad to keep flying his kite that day.
- (D) Why Ken spent two weeks making a kite for the old man.

**Pass 1 正解與解析**

**正解 (B)**：本文前半段描述 Ken 的風箏 Wind Dancer 被強風吹走而遺失，他四處尋找卻找不到；後半段描述老先生撿到風箏並送還給他。雖然 Ken 沒有贏得任何獎項，仍修好風箏、開心地放到日落。(B) 完整涵蓋「風箏失而復得」與「仍享受風箏節」兩大情節重點，故選 (B)。

- (A) 與文中「he did not win any prize that day」矛盾，Ken 並未贏得比賽。
- (C) 與文末情節相反，找回風箏後 Ken「flew Wind Dancer happily until the sun went down」，並未因難過而放棄飛風箏。
- (D) 混淆細節：Ken 花兩週製作風箏是為了參加風箏節比賽，並非為老先生製作。

**Pass 2 盲解理由**

故事描述 Ken 的風箏在風箏節上被強風吹走，一位老先生依風箏上的姓名與電話將它送還，Ken 雖未得獎仍修好線軸開心地飛到日落。全文重點是失去與尋回風箏並享受節日，選項 C 的實質內容最符合主旨；A 與文中他繼續飛行相矛盾，B 誤指風箏是為老先生製作，D 則與「未贏得任何獎」明顯不符。

**anchorQuote 原文對照**

> 針對長短篇故事、科普短文、公告海報、社群訊息及對話文體，訓練主旨掌握、細節定位、克漏字銜接與推論判斷。

---

