# 批次 AI 補充題審題報告：batch-20270101-english

- **產出日期**：2027-01-01
- **Batch Token**：`batch20270101english`
- **模式**：正式發布候選
- **Spec / Pipeline 版本**：1.0.0 / 1.0.0

## 統計摘要

| 項目 | 數值 |
|---|---|
| 總處理題數 | 10 |
| 通過（passed） | 8 |
| 攔截（flagged） | 2 |
| 失敗（error） | 0 |
| 預去重淘汰（dedup_rejected） | 0 |
| 可疑率（(flagged+error)/evaluated） | 20.00% |
| Token 用量（in / out） | 22721 / 4774 |
| 累計費用 | $0.0185 USD |

## 通過題目明細（共 8 題）

### `ai-english-batch20270101english-1`（english / 3-Ⅳ-10）

- **章節 / 知識點**：`english:grammar-syntax` / 複合句、關係子句與連接詞 (`english:grammar-syntax:clauses-connectors`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `A`｜Pass 2 = `A`｜agreed = `true`

**題幹**

Emma couldn't decide ______ to buy the red dress or the blue one, so she asked her sister for advice.

**選項**

- (A) whether
- (B) that
- (C) what
- (D) which

**Pass 1 正解與解析**

句意為「無法決定**是否**要買紅色還是藍色的洋裝」，表示猶豫、二選一的疑慮時，使用名詞子句引導詞 whether（whether... or...）。that 引導肯定敘述子句，不合句意；what、which 語意不通。故選 (A)。

**Pass 2 盲解理由**

句中出現「or」連接兩個選項，表示 Emma 無法決定「要不要（是否）」買紅裙或藍裙，需用 whether 構成「whether...or...」的不定詞結構。which 與 what 後接不定詞時不與 or 搭配表二選一，that 亦無疑問或選擇語義。

**anchorQuote 原文對照**

> 掌握名詞子句（that / whether / wh-）、關係代名詞（who / which / that）、從屬連接詞與感官／使役動詞補語結構。

---

### `ai-english-batch20270101english-2`（english / 3-Ⅳ-11）

- **章節 / 知識點**：`english:reading-comprehension` / 主旨、細節與事實／意見推論 (`english:reading-comprehension:main-idea-inference`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `A`｜Pass 2 = `A`｜agreed = `true`

**題幹**

Read the following notice from a community library:

**Library Closed for Renovation**
The Hillside Library will be closed from June 3 to June 24. We are adding more study rooms and a new children's area. During this time, please return your books to the blue box outside the front gate. Online services and the e-book library will remain open as usual. We are sorry for any trouble this may cause, and we look forward to seeing you on June 25!

According to the notice, which is true?

**選項**

- (A) People may still borrow e-books while the library is closed.
- (B) The blue box outside the gate will be removed on June 25.
- (C) The children's area is closed because it is too old.
- (D) Study rooms can be reserved online before June 3.

**Pass 1 正解與解析**

告示明確寫出「Online services and the e-book library will remain open as usual」，故閉館期間仍可借閱電子書，(A) 正確。(B) 告示未提及藍色還書箱會被移除，屬過度推演；(C) 兒童區是「新增」的設施，並非因老舊而關閉；(D) 告示僅說明新增更多自習室，未提供線上預約資訊。

**Pass 2 盲解理由**

公告明確指出線上服務與電子書圖書館（e-book library）在閉館期間照常開放，因此民眾仍可借閱電子書。其餘選項皆為過度推演：藍色還書箱未提將於6月25日移除、兒童區是新增而非因老舊關閉、也未提及可線上預約自習室。

**anchorQuote 原文對照**

> 閱讀圖表與多段文章時先掃讀標題與問題關鍵字定位資訊，區分原文明確陳述、合理推論與過度推演的干擾選項。

---

### `ai-english-batch20270101english-3`（english / 3-Ⅳ-12）

- **章節 / 知識點**：`english:reading-comprehension` / 主旨、細節與事實／意見推論 (`english:reading-comprehension:main-idea-inference`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `B`｜Pass 2 = `B`｜agreed = `true`

**題幹**

Nina is looking for a weekend job. She saw this ad on the school bulletin board:

**Part-Time Helper Wanted at Sunshine Bakery**

- Work hours: Saturdays and Sundays, 8 a.m. – 1 p.m.
- Pay: $180 per hour
- Duties: packing bread, taking orders, cleaning tables
- No experience needed, but you must be able to ride a bike to deliver cakes to nearby customers.

Nina has swimming lessons every Saturday morning, but she is free on Sundays and owns a bike. According to the ad, which is most likely true?

**選項**

- (A) Nina cannot take the job because she has no work experience.
- (B) Nina could work only on Sundays if the bakery allows it.
- (C) Nina will be paid $180 for the whole weekend of work.
- (D) Nina does not need to deliver cakes if she works at the bakery.

**Pass 1 正解與解析**

廣告指出工作時間為週六與週日，且需騎腳踏車送蛋糕；Nina 週六早上有游泳課但週日有空，且有自己的腳踏車，因此 (B)「若麵包店允許，她可以只在週日上班」是最合理的推論。(A) 錯誤，廣告寫明 No experience needed；(C) 錯誤，$180 是每小時的工資，非整個週末的工資；(D) 錯誤，騎車送蛋糕是工作要求之一，無法免除。

**Pass 2 盲解理由**

廣告寫明工作時間為週六與週日，而Nina週六上午有游泳課但週日有空，因此若麵包店允許，她最可能只能選擇週日上班。B項錯在騎自行車送蛋糕是必要工作內容，C項的$180是每小時工資而非整個週末的薪水，D項廣告明說不需要經驗。

**anchorQuote 原文對照**

> 閱讀圖表與多段文章時先掃讀標題與問題關鍵字定位資訊，區分原文明確陳述、合理推論與過度推演的干擾選項。

---

### `ai-english-batch20270101english-4`（english / 3-Ⅳ-6）

- **章節 / 知識點**：`english:grammar-syntax` / 複合句、關係子句與連接詞 (`english:grammar-syntax:clauses-connectors`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `B`｜Pass 2 = `B`｜agreed = `true`

**題幹**

Ted still remembers the bakery ______ he bought fresh bread every morning when he lived in Tainan.

**選項**

- (A) which
- (B) where
- (C) that
- (D) when

**Pass 1 正解與解析**

先行詞 the bakery 在關係子句中作地點副詞（he bought bread **at the bakery**），故須使用關係副詞 where，選 (B)。若選 (A) 或 (C)，子句內會缺少介系詞而文法不完整；(D) when 僅用於時間先行詞。

**Pass 2 盲解理由**

先行詞 the bakery 是地點，且子句 he bought fresh bread 中不缺受詞，需用關係副詞 where（= in which）引導表地方的分詞子句。

**anchorQuote 原文對照**

> 掌握名詞子句（that / whether / wh-）、關係代名詞（who / which / that）、從屬連接詞與感官／使役動詞補語結構。

---

### `ai-english-batch20270101english-5`（english / 3-Ⅳ-7）

- **章節 / 知識點**：`english:reading-comprehension` / 克漏字與篇章連貫 (`english:reading-comprehension:cloze-discourse`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `B`｜Pass 2 = `B`｜agreed = `true`

**題幹**

Ken 在社群平台上和同學 Amy 聊天。請依對話內容選出最適合填入空格 (44) 的選項。

**Ken:** Amy, are you still going to the beach with us this Saturday?

**Amy:** I'd love to, but my mom asked me to look after my little brother that day.

**Ken:** No problem. **(44)**

**Amy:** Great! I'll tell her tonight. Thanks for understanding.

(A) How about moving it to next Saturday then?
(B) Why don't you bring your brother with us?
(C) You should tell your mom to change her plan.
(D) I think your brother needs to stay home alone.

**選項**

- (A) How about moving it to next Saturday then?
- (B) Why don't you bring your brother with us?
- (C) You should tell your mom to change her plan.
- (D) I think your brother needs to stay home alone.

**Pass 1 正解與解析**

Amy 說無法去海灘是因為要照顧弟弟，接著 Ken 說「No problem」，而 Amy 回答「I'll tell her tonight」表示會告訴媽媽這個新安排，可知 Ken 的提議與弟弟同行有關，故選 (B)「何不帶弟弟一起去？」。(A) 改期無法解釋 Amy 要「告訴媽媽今晚的安排」；(C)(D) 語氣不合且與後文感謝理解的反應不符。

**Pass 2 盲解理由**

Amy 說週六要照顧弟弟而無法去海灘，Ken 回應後 Amy 表示「Great! I'll tell her tonight」，代表 Ken 提出的建議需要轉達給媽媽，最合理的內容是邀弟弟一起同行（帶弟弟一起去海灘），這樣 Amy 才會去告訴媽媽這個新安排。其他選項不是過度改動行程，就是不合理的建議。

**anchorQuote 原文對照**

> 作答克漏字須同時檢查前後句代名詞指涉、轉折邏輯與時態延續，避免只看單一空格附近字詞。

---

### `ai-english-batch20270101english-6`（english / 3-Ⅳ-8）

- **章節 / 知識點**：`english:reading-comprehension` / 克漏字與篇章連貫 (`english:reading-comprehension:cloze-discourse`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `A`｜Pass 2 = `A`｜agreed = `true`

**題幹**

Beth 在學校的留言板上看到一段關於校外教學的通知，但其中有一個句子被遮住了。請根據前後文，選出最適合填入空格的選項。

**Notice for Our Field Trip**

Next Friday, all Grade 9 students will visit the City Science Museum. The bus will leave from the school gate at 8:30 in the morning. ______ Students who want to eat there should bring their own lunch boxes. We will return to school at about 4:00 p.m. Please be on time!

**選項**

- (A) Lunch will not be provided by the museum.
- (B) The museum is closed on weekends.
- (C) Students must wear their sports shoes on the bus.
- (D) Parents are welcome to join the trip.

**Pass 1 正解與解析**

空格後一句說「Students who want to eat there should bring their own lunch boxes」（想在博物館用餐的學生需自備餐盒），由此可推知空格應說明「博物館不供應午餐」，故選 (A)。(B) 與校外教學日期無關；(C)、(D) 雖與活動相關，但無法銜接後句「自備餐盒」的轉折邏輯。

**Pass 2 盲解理由**

空格後句提到想吃東西的學生需自備午餐盒，說明博物館不供應午餐，前後句銜接最合理。其他選項如博物館週末休館、穿運動鞋或家長參加，皆與後文的午餐話題無邏輯關聯。

**anchorQuote 原文對照**

> 作答克漏字須同時檢查前後句代名詞指涉、轉折邏輯與時態延續，避免只看單一空格附近字詞。

---

### `ai-english-batch20270101english-7`（english / 5-Ⅳ-3）

- **章節 / 知識點**：`english:grammar-syntax` / 時態、語態與助動詞 (`english:grammar-syntax:tense-voice`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `C`｜Pass 2 = `C`｜agreed = `true`

**題幹**

Winnie was excited because her new dress, which was made by her grandmother, ______ for her birthday party. She couldn't wait to wear it.

**選項**

- (A) was washing
- (B) has been washed
- (C) had been washed
- (D) is washed

**Pass 1 正解與解析**

主句為過去式 was excited，洋裝是「在生日派對之前」已被洗好，應用過去完成式被動語態 had been washed。洋裝與洗之間為被動關係，故選 (C)。(A) 主動且時態不符；(B) 現在完成式與過去情境不符；(D) 現在簡單式被動亦與過去敘述不符。

**Pass 2 盲解理由**

裙子是被洗（被動語態），且洗的動作發生在 was excited（過去）之前，需用過去完成式被動 had been washed。選項 A 為主動進行、B 為現在完成式、C 為現在式，時態皆不符。

**anchorQuote 原文對照**

> 先確認時間副詞與前後子句時態一致性，再判斷主詞與動詞之間是主動或被動關係，留意完成式與進行式使用時機。

---

### `ai-english-batch20270101english-8`（english / 9-Ⅳ-1）

- **章節 / 知識點**：`english:reading-comprehension` / 主旨、細節與事實／意見推論 (`english:reading-comprehension:main-idea-inference`)
- **模型（Pass 1 / Pass 2）**：`glm-5.3-flash` / `glm-5.3-flash`
- **雙趟答案**：Pass 1 = `C`｜Pass 2 = `C`｜agreed = `true`

**題幹**

Read the following message posted on the school class group:

**From: Ms. Chen (Class Teacher)**
Hi, everyone. Tomorrow's class trip to the Science Museum is still on, but the weather report says it will rain all day. Please bring an umbrella and wear your raincoat over the school uniform. Also, we will not have the picnic in the park as planned. Instead, we will eat lunch at the museum's food court. Don't forget to arrive at school ten minutes earlier than usual, or you may miss the bus.

According to the message, which is true about tomorrow's trip?

**選項**

- (A) Students should get to school at the usual time.
- (B) The trip will be canceled because of the rain.
- (C) Students will have lunch inside the museum area.
- (D) Students need to wear their raincoats instead of the uniform.

**Pass 1 正解與解析**

訊息中明確說明因下雨取消公園野餐，改在 the museum's food court（博物館美食街）用餐，故選 (C)。(A) 與「arrive at school ten minutes earlier than usual」相反；(B) 與「is still on」矛盾；(D) 原文是將雨衣穿在制服外面，並非以雨衣取代制服，皆可排除。

**Pass 2 盲解理由**

文中明確指出取消公園野餐，改到博物館的美食街（food court）吃午餐，故學生會在博物館區域內用餐。A 錯在需提早十分鐘到校；B 錯在行程照常舉行；D 錯在雨衣是穿在校服外面，並非取代校服。

**anchorQuote 原文對照**

> 區分原文明確陳述、合理推論與過度推演的干擾選項。

---

## 未通過題目摘要（僅供稽核，未寫入發布檔）

| Task Key | 狀態 | 原因 / 說明 |
|---|---|---|
| `english:3-Ⅳ-16:0` | `flagged` | 章節引句未出現在來源要點（anchor_quote_not_found）：引句未出現在單一章節摘要或知識點內文中 |
| `english:3-Ⅳ-9:0` | `flagged` | 章節引句未出現在來源要點（anchor_quote_not_found）：引句未出現在單一章節摘要或知識點內文中 |

