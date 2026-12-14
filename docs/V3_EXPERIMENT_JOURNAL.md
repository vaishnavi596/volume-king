# BOT KING V3 — प्रयोग की डायरी (कहानी, नियम, आगे का रास्ता)

यह फ़ाइल इसलिए है कि हम भटकें नहीं। हर नया बदलाव पहले यहाँ की "अटल नियम" और "अभी चल रहे नियम" से मिलाया जाए। एक छोटा गलत सुधार पूरा सिस्टम बिगाड़ सकता है।
**पिछली बार ठीक किया:** सोमवार 14 Dec 2026 10:30 IST (कोड B557, `a413218`)। ऊपर का हिस्सा हर बार ताज़ा रखें; नीचे की "विस्तृत डायरी" तारीख़ के क्रम में है (पुराना पहले, नया बाद में)।

## अटल नियम (मालिक का फ़ैसला, बिना उनके कहे नहीं बदलना)
1. सिर्फ़ पेपर ट्रेडिंग। असली ऑर्डर बंद।
2. टोकन/चाबी चैट या कोड में कभी नहीं। PIN और TOTP की चाबी सिर्फ़ सर्वर की root-600 फ़ाइल में, मालिक ख़ुद डालते हैं; लॉग/रिपोर्ट में कुछ नहीं छपता। Dhan टोकन अब सर्वर का "टोकन कीपर" (B531) बनाता और जाँचता है — ऐप का "Dhan जुड़ें" या Dhan वेब पर नया टोकन न बनाएँ (पुराना टोकन बंद हो सकता है)।
3. बदलाव मालिक की "हाँ/ओके" के बाद ही; पहले CI हरी देखकर ही अगला कदम; हर नया सुधार बंद-स्विच (env/prefs) के साथ; बड़े काम एक साथ, छोटे-छोटे कमिट नहीं।
4. बाज़ार चलते समय का सुधार पेपर पर तुरंत लगता है (मालिक का नियम), पर बोट का वोट, सौदे के नियम और थ्रेशोल्ड तभी बदलें जब मालिक कहें।
5. नया डेटा/ट्रैक सिर्फ़ "दर्ज" होते हैं (छाया ट्रैक), असली सौदे पर असर नहीं।
6. SSK रोटेशन स्क्रिप्ट और daily-loss सीमा मालिक का फ़ैसला है।
7. रविवार रात 22:00 IST के बाद या सोमवार बाज़ार से ठीक पहले कुछ नया नहीं भेजना।
8. GitHub कमांड पर्ची (B529/B530) सिर्फ़ तय कमांड चलाती है, कोई खुला shell नहीं; इसकी चाबी (बैकअप वाली GitHub चाबी) मालिक के GitHub खाते की सुरक्षा पर टिकी है — 2-चरण सत्यापन चालू रखना।

## अभी चल रहे नियम (14 Dec 10:30 IST, कोड से मिलाए हुए)
- **दिशा:** असली पेपर सौदे **सीधे** (संकेत की दिशा में)। उल्टा सौदा पेपर-जुड़वाँ बनकर चलता है (kind I)। (12 Dec से, B533)।
- **वोट:** बॉक्स T, C, M, F, O में से कम से कम 4 की संख्या वाली पंक्ति चाहिए; M की पंक्ति में b/s नहीं होता, इसलिए असल वोट T, C, F, O का 4/4 बनता है। जिस नाम में F या O खाली हो उस पर वोट नहीं बनता (TMCV में F/O मिलते ही नहीं)।
- **स्टॉप/टारगेट:** सिंपल मोड, ऑप्शन-प्रीमियम पर ±5%, कोई औसत/सलाहकार/समय-निकास नहीं; पहले 1–5 मिनट में −3% पर कटौती; +3% पर स्टॉप प्रवेश-भाव पर (B534); 15:15 स्क्वेयर-ऑफ़; ₹25 प्रति ऑर्डर।
- **लॉट:** 14:00 से पहले नए सौदे आधे लॉट (B536)।
- **प्रवेश की रोक:** 09:30 से पहले कोई नया सौदा नहीं (B555); underlying VWAP से 3 ATR से ज़्यादा दूर हो तो नहीं (B535); सबसे नई 1-मिनट कैंडल 300 s से पुरानी हो तो नहीं (B554); पुष्टि के बाद F 60 s या O 120 s से पुराना हो तो अगली जाँच तक रुकना (B553)।
- **बाहर रखे नाम (17 Dec तक):** TECHM, HEROMOTOCO, SHRIRAMFIN, TRENT, GRASIM — सौदा नहीं, पूल में जगह भी नहीं (B537/B549)।
- **सुरक्षित ज़ोन:** NIFTY की बड़ी चाल पर नया सौदा रुकता था; B538 (टेस्ट) में ट्रेंड-दिन पर NIFTY की दिशा वाले सौदे की छूट।
- **डेटा:** न्यूज़ बॉक्स और 9:20/9:15/9:25 OI लॉक बंद (B542/B543); फ़ोन अब सिर्फ़ दिखाता है, वॉचलिस्ट का बॉक्स-वोट सर्वर से (B547)। सुबह का F/O ताज़ा करना और पिछले दिन का O वोट में न गिनना (B556/B557)।
- **छाया ट्रैक (सिर्फ़ दर्ज):** उल्टा-तुरंत, सीधा-तुरंत, रुझान-दिन, शैडो वोट F0.8/C0.4/T0.2 (WV), स्टॉप/टारगेट ग्रिड 3/4/5% × 3/4/5/6%, बाज़ार की दिशा का टैग, गहरा रिकॉर्ड (B551)।
- **ऐप:** APK 2.4.0 (12 Dec 22:11 इंस्टॉल); हल्का होम + "रिपोर्ट" टैब; सेटिंग्स सर्वर पर; OTA बिना ऐप बंद किए।

## आज (सोमवार 14 Dec) की स्थिति
- सर्वर 10:19 पर `d6ad7b6` (B556) पर, दोनों सेवाएँ चालू, RAM ~42% खाली। B557 (`a413218`) की CI हरी, सर्वर खुद उठाएगा।
- पहला दिन जिसमें असली सौदे सीधे हैं (शुक्रवार तक उल्टे थे) — इसलिए सोमवार की तुलना शुक्रवार से सीधी नहीं।
- मालिक पूरी रिपोर्ट खाली होकर भेजेंगे; फिर साथ बैठकर विश्लेषण, और सुधार एक ही बार में।

## समीक्षा-सूची (एक के बाद एक)
1. आज की रिपोर्ट (15:40 के बाद, `sha a413218` या बाद का): असली सीधे सौदे बनाम उल्टा-जुड़वाँ (I), तुरंत/रुझान-दिन/WV शैडो, ग्रिड का सबसे अच्छा जोड़ा, बाज़ार की दिशा के हिसाब से तालिका, सुस्ती-तालिका।
2. B534 की 1–5 मिनट कटौती और +3% पर प्रवेश-स्टॉप: कितनी बार कटा, कितनी बार बाद में लौटा।
3. 14:00 से पहले आधे लॉट का असर; 09:30 की शुरुआत से कितनी सुबह की चाल छूटी।
4. 5 बाहर रखे नाम: 17 Dec को लौटाना या स्थायी रूप से बदलना।
5. सुरक्षित ज़ोन + ट्रेंड-दिन (B538) टेस्ट के नतीजे।
6. डेटा ताज़गी (डाइजेस्ट के F/O की उम्र, `cy/sf/so/e`, `on=`/`ox=`), RAM/Doctor की लाइनें।
7. M/O बॉक्स वोट में रहें या नहीं, F/O खाली नाम (TMCV), वोट नहीं बनने वाले नामों की सूची।
8. टोकन कीपर: `token_health` से पुष्टि कि स्वचालित नवीनीकरण चला (पहला ~12 Dec 20:30 IST)।
9. सुस्त नाम बदलना (54 के भीतर पहले)।

## खुली शॉर्टलिस्ट (कुछ छूटे नहीं)
- 14:00 से पहले जीत 27% बनाम बाद 54% (एंट्री-समय); 14:00-केवल का विचार लगाया नहीं गया।
- ADX/रुझान नियम; अंडरलाइंग-आधारित स्टॉप; ऑप्शन स्प्रेड डेटा; सेक्टर-इंडेक्स डेटा।
- "पुलबैक के बाद एंट्री" ट्रैक (मालिक का विचार) — अभी बना नहीं।
- TRENT का बार-बार प्रवेश (अभी 17 Dec तक बाहर, पर "एक ही दिशा दोबारा" ब्लॉक की जाँच बाकी)।
- ऐप का हैंग: कारण पक्का नहीं (B520 के लॉग लगे हैं; नया APK 2.4.0 आने के बाद दोबारा आया तो रिपोर्ट सहित समय बताना)।
- सर्वर कंट्रोल के नतीजे का "कॉपी" बटन खाने के ऊपर (अगला OTA)।
- अगला APK: ऐप बंद होने पर भी सूचना (मालिक की हाँ); Android का Google बैकअप बंद करना (मालिक ने तय नहीं किया)।
- 2027 की NSE छुट्टी सूची 1 जनवरी से पहले जोड़नी है।
- 4G AI रोडमैप ("ओके" की प्रतीक्षा)।
- V1/V2 पुरानी चीज़ें /home/opc/_archive_v1v2 में रखना (मिटाना नहीं; V3 की सेहत देखकर) — अभी नहीं किया।
- सर्वर का M बॉक्स कभी वोट में नहीं गिना जाता — सोमवार की टेप से फ़ैसला (मालिक की हाँ चाहिए)।
- मालिक का फ़ैसला बाकी: daily-loss सीमा, SSK रोटेशन।

## मालिक की मूल सोच (याद रखने को)
- चाल टुकड़ों में आती है: चढ़ाई → करेक्शन → चढ़ाई। एक झटके में बड़ी चाल साल में बहुत कम दिन। पैसा तब बनता है जब बाज़ार करेक्शन के बाद दोबारा अपनी दिशा पकड़े। (जाँचने योग्य परिकल्पना: "पुलबैक के बाद एंट्री" ट्रैक — अभी बना नहीं।)
- ±5% की चाल ठीक लगी; अब 4/5 के जोड़ों की बारीक जाँच और सौदों की संख्या बढ़ाना।
- 1 लॉट पर ₹400–2,000 प्रति सौदा काफ़ी है; खर्च ₹50।
- 54 में से सुस्त नाम हटाकर सक्रिय नाम लेना (पहले 54 के भीतर रैंकिंग; बाहर के नाम सोमवार के बाद, सीमित डेटा के साथ)।

# विस्तृत डायरी (तारीख़ के क्रम में, पुराना पहले)

## 11 Dec 2026 (शुक्रवार)

### शुक्रवार 11 Dec — दिन की कहानी (प्रयोग का पहला दिन)
- 09:26 पहला सौदा। "सौदा क्यों नहीं" की चिंता झूठी निकली: बॉट को 2 पुष्टि चक्र + 180 s की स्थिर दिशा चाहिए।
- B516: प्रयोग के सौदों में B474 का स्टॉप-ऊपर-चढ़ाना/टारगेट-बढ़ाना बंद (सादा ±5%)। सुबह के पहले दो सौदे (TITAN, ADANIENT) इसलिए साफ़ ±5% नहीं थे।
- B515/B517/B521/B523: रिपोर्ट/Doctor की RAM समस्या। रिपोर्ट बनाते समय ~200–330 MB की अस्थायी प्रोसेस बनती थी → RAM <6% → Doctor रनर रीस्टार्ट करता था। अब 3 लगातार जाँच चाहिए, और रिपोर्टें एक-एक करके बनती हैं।
- B518–B519: निकास के बाद प्रीमियम की चाल (60 मिनट), छोड़े गए नामों की 10/15 मिनट की चाल, चार ट्रैक (असली उल्टा / सीधा-जुड़वाँ / उल्टा तुरंत / सीधा तुरंत)।
- B520: ऐप के हैंग की जाँच के लिए जीवनचक्र/लूप-गैप लॉग।
- B522: रुझान-दिन ट्रैक (NIFTY खुले से ≥0.5% और संकेत उसी दिशा में → सीधा काग़ज़ी सौदा, VIX नियम बिना; सुरक्षित क्षेत्र के अंदर भी रिकॉर्ड)।
- B524: वॉचलिस्ट में हटे हुए डिफ़ॉल्ट नाम वापस लाने का बटन।
- B525: हर ट्रैक पर बाज़ार की दिशा का टैग, शिखर, निकास के बाद 30 मिनट की चाल।
- B526/B528: सभी नामों की सुस्ती-तालिका (दायरा, 15 मिनट चाल, ≥0.15% पहुँच, संकेत सही, पुलबैक, पलटे)।
- B527: स्टॉप 3/4/5% × टारगेट 3/4/5/6% का ग्रिड, हर ट्रैक पर।
- आज के आँकड़े (14:00 तक): 10 सौदे, 5 जीते, कुल लगभग −₹1,630; पिछले दिन −₹7,000 से −₹23,000। "सुरक्षित क्षेत्र" 13:51 से लग गया (NIFTY दिन की चाल 1.4%) — यानी तेज़ एकतरफ़ा बाज़ार में बॉट अपने आप रुक जाता है। यह जाँच का मुख्य बिंदु है।

## GitHub कमांड पर्ची (B529, 11 Dec 2026 शाम) — लैपटॉप के बिना सर्वर कमांड
मालिक का फ़ैसला (11 Dec 16:42): "इस वे को बनाएं", हर कदम इसी जर्नल में।
- **कैसे चलता है:** सर्वर का अपडेटर (हर मिनट वाला टाइमर) अब निजी repo `4g-ai-memory` की फ़ाइल `server-cmd/request.json` भी देखता है। चाबी वही जो रात का बैकअप इस्तेमाल करता है (`/etc/bot-king/backup-token`, सिर्फ़ root, कभी छपती नहीं)। कोई नया पोर्ट, नई SSH चाबी या नया टाइमर नहीं।
- **पर्ची का रूप:** `{"id": "c001", "action": "status", "at": <epoch सेकंड>}`। एक id सिर्फ़ एक बार चलती है; 30 मिनट से पुरानी पर्ची नहीं चलती ("expired")।
- **नतीजा:** `server-cmd/result.md` में (id, action, ok, IST समय, आउटपुट)। टोकन/चाबी जैसी चीज़ें `[masked]`। सर्वर पर हर रन का लॉग `ghcmd-log.jsonl` (आख़िरी 500)।
- **सिर्फ़ तय कमांड (कोई खुला shell नहीं):** status, timers, disk_ram, log_runner, log_gateway, log_updater, log_doctor, log_backup, report_health, report_market, report_orders, restart_runner, restart_gateway, restart_all, update_now, replay_now। फ़ोन की बटन-माँग को पहले मौका मिलता है।
- **सेटअप:** अलग कमांड नहीं — यह अपडेटर स्क्रिप्ट के साथ अपने-आप सर्वर पर पहुँचता है (CI हरी होने पर)। Dhan टोकन, ट्रेडिंग नियम और प्रयोग की सेटिंग को हाथ नहीं लगाया।
- टेस्ट: `tests/test_b529_github_command_note.py` (एक बार चलना, पुरानी पर्ची, अनजान कमांड, टोकन छिपाना)।
- **B529 CI:** Full Regression Gate #48771798375 हरी (SHA 049217b)।
- **B530 (मालिक का सवाल: क्या सर्वर का सारा डेटा भी पहुँचेगा?):** पर्ची से पढ़ने वाली चार और कमांड — `paper_today` (आज के पेपर सौदे ट्रैक/टैग-वार, जीत, नेट), `journal_tail` (सिग्नल जर्नल की आख़िरी 40 पंक्तियाँ), `memory_summary` (मेमोरी बैंक की तालिकाएँ, गिनती, आख़िरी पंक्तियाँ; सिर्फ़-पढ़ने मोड), `backup_now` (पूरा बैकअप तुरंत निजी repo में)। ट्रैक-तुलना के लिए `report_market`/`report_orders`।
- **B530 CI:** #48772333468 हरी (SHA 243b0cc); सर्वर ने 16:58 IST पर अपने-आप लगाया (UPDATED_OK), कोई सेटअप कमांड नहीं।
- **आख़िर तक जाँच (11 Dec 17:01–17:02 IST):** पर्ची c001 `status` → runner/gateway/timer active, RAM 945/585 MB उपयोग; पर्ची c002 `paper_today` → आज 16 उल्टे सौदे, 8 जीत, नेट −₹1,878। दोनों नतीजे लगभग 1 मिनट में `server-cmd/result.md` में आए।
- देखी गई बात (सोमवार सूची के लिए): TITAN 4750 CE 09:26–09:30 का कारण STOP_LOSS दर्ज है पर निकास 98.55 > प्रवेश 95.75 और नेट +440 — कारण-लेबल की जाँच करनी थी — B540 ने सुधार दिया (मुनाफ़े में उठा स्टॉप अब "मुनाफ़ा बचा" लिखा जाता है)।


## Dhan टोकन रोज़ अपने-आप (B531, 11 Dec 2026 रात)
- **दिक़्क़त:** Dhan पर टोकन "रिन्यू" दिखता था, फिर भी ऐप रोज़ "टोकन ख़त्म" कहता था और टोकन दोबारा डालना पड़ता था।
- **कारण (सर्वर के लॉग से पक्का):** सर्वर का RenewToken 7 Dec (B445) से एक बार भी सफल नहीं हुआ — 11 Dec 17:45–18:15 IST हर बार Dhan ने `DH-906 Invalid Token` लौटाया, 19:45 IST से "expired"। Dhan Web पर बना नया टोकन सर्वर तक नहीं पहुँचता; ऐप की "टोकन" जाँच सिर्फ़ सहेजी गई तारीख़ (`dhan-expiry-view.json`) पढ़ती थी, Dhan से नहीं पूछती थी। 21:54 IST पर सर्वर का टोकन Dhan ने `DH-901` से ठुकराया।
- **मालिक का फ़ैसला (11 Dec):** रास्ता 1 — सर्वर ख़ुद Client ID + PIN + TOTP से रोज़ नया टोकन बनाए।
- **क्या बना:**
  - `backend/dhan_totp_keeper.py` — हर 10 मिनट Dhan के `/v2/profile` से असली जाँच; टोकन अमान्य हो या 2 घंटे से कम बचे तो PIN+TOTP से नया टोकन, profile से जाँचकर ही बदलना (root 600)। नेटवर्क गड़बड़ी पर कभी नया टोकन नहीं; दो कोशिशों में कम से कम 10 मिनट; Dhan ने PIN/TOTP ठुकराया तो रुक जाता है (खाता लॉक न हो) जब तक इंस्टॉलर दोबारा न चले।
  - `ops/install_dhan_totp_keeper.sh` — एक बार `sudo` से; PIN और TOTP secret छिपे prompt पर, सिर्फ़ `/etc/bot-king/dhan-totp-keeper.env` (root 600) में; पहला टोकन तुरंत बनाकर जाँचता है; पुराना RenewToken टाइमर बंद।
  - ऐप/Doctor की "टोकन" जाँच अब कीपर की ताज़ा Dhan-जाँच (`dhan-token-health.json`, 45 मिनट तक ताज़ा) से; न मिले तो पुराना तरीका।
  - पर्ची की दो नई कमांड: `token_health` (कीपर की आख़िरी Dhan जाँच + लॉग), `token_check_now` (एक जाँच अभी)।
  - `dhan_expiry_store` / `dhan_renewal_policy` अब `totp_generated` स्रोत मानते हैं (RenewToken उस पर कभी नहीं चलता)।
- ट्रेडिंग नियम/ऑर्डर: कोई बदलाव नहीं (पेपर ही)। टेस्ट: `tests/test_b531_dhan_totp_keeper.py` (नक़ली Dhan, कोई नेटवर्क नहीं)।
- **B531b (11 Dec 22:21 IST):** पहली इंस्टॉल में Dhan ने 200 + "Unauthorized Request" लौटाया (कोई टोकन नहीं)। कीपर ने तुरंत रोक लगाई (दोबारा कोशिश नहीं)। संभावित कारण: पहला कोड तीनों मान query और form-body दोनों में भेजता था — Dhan के सर्वर को हर मान दो बार ("id,id") मिल सकता है। सुधार: Dhan के दस्तावेज़ वाला रूप (सिर्फ़ query, ख़ाली POST); विफलता पर Dhan का पूरा जवाब (गुप्त हटाकर) दिखे; इंस्टॉलर सर्वर घड़ी (NTP) और client id के आख़िरी 4 अंक दिखाए।
- **चालू (11 Dec 22:31 IST):** तीसरी बार इंस्टॉलर चलाया (Dhan लॉगिन का सही PIN) → `KEEPER_INSTALL_OK`, नया टोकन Dhan profile से जाँचा, 12 Dec 22:32 IST तक, data plan active। दूसरी कोशिश पर Dhan ने `Invalid Pin` कहा था; दोनों विफलताओं के बाद 10 मिनट वाले टाइमर ने दोबारा कोशिश नहीं की (HOLD, जैसा बनाया)।
- **पर्ची से जाँच:** c103 `token_health` → profile_ok, 24.0 घंटे बचे; c104 `report_health` → "Dhan टोकन (Dhan से जाँचा 22:31): चालू • बचे 24.0 घंटे"।
- **आगे अपने-आप:** हर 10 मिनट Dhan से जाँच; 2 घंटे से कम बचें तो नया टोकन (पहला ~12 Dec 20:30 IST)। सोमवार 09:15 से पहले कोई हाथ का काम नहीं। PIN बदलें तो वही इंस्टॉलर एक बार दोबारा चलाना है।


## 12 Dec 2026 (शनिवार, बाज़ार बंद — सुधार और ऐप)

## नुकसान-जाँच के सुधार (B532–B540, 12 Dec 2026 दोपहर) — लगे हुए
मालिक के फ़ैसले (12 Dec 11:13–12:05): आधा लॉट, सीधा ट्रैक। सब पेपर।
- B532 a9c07e4: अपडेटर बिना-गेट वाले नए कमिट पर नहीं अटकता — आख़िरी हरे कमिट (`ci-green`) पर लौटता है।
- B533 41ad515: असली पेपर सौदे फिर सीधे; उल्टा ट्रैक पेपर-जुड़वाँ (kind I)।
- B534 cb24e50: सिंपल-मोड सौदा पहले 1–5 मिनट में −3% पर कटे; +3% पर स्टॉप प्रवेश पर।
- B535 6692c49: underlying VWAP से 3 ATR से ज़्यादा दूर हो तो प्रवेश नहीं।
- B536 9c85dee: 14:00 से पहले नए सौदे आधे लॉट।
- B537 9e0f8a7: TECHM, HEROMOTOCO, SHRIRAMFIN, TRENT, GRASIM 17 Dec तक बाहर।
- B538 d9f25ea: सुरक्षित ज़ोन में ट्रेंड-दिन NIFTY की दिशा वाले सौदे (टेस्ट)।
- B539 bc8fafe: शैडो वोट ट्रैक F 0.8 / C 0.4 / T 0.2 (kind WV), सीमा 70।
- B540 e1a2acf: शैडो 15:15 पर बंद, बिना टिक के भी; मुनाफ़े में उठे स्टॉप पर निकास "मुनाफ़ा बचा" लिखा जाता है।
- सर्वर पर लगा: e1a2acf, 12 Dec 17:57 IST, UP_TO_DATE।


## ऐप हल्का करना — 8 कदम की योजना (12 Dec 2026, चालू काम) — रुकने पर यहीं से आगे
मालिक का फ़ैसला (12 Dec 13:31): "हाँ, यह भी ठीक है" + दो जोड़: (a) वॉचलिस्ट के 54 नामों में हर नाम को उसका अपना सही वोट % मिले; (b) "चाल" ग्रिड में जितने दिन का डेटा है सब दिखे (12, 20, 40…), दाएँ-बाएँ स्क्रॉल, काटा न जाए। 13:33/13:34: आख़िरी कदम नया APK — पुराना ऐप पूरा हटाकर साफ़ इंस्टॉल, फिर मोबाइल नंबर + पिन से सर्वर लॉगिन; उसके बाद OTA ऐप चलते-चलते लगे। APK बनाने से पहले मालिक से एक बार बात।
**काम का नियम:** हर कदम अलग छोटा कमिट, हर सर्वर बदलाव का env बंद-स्विच, CI हरी होने पर ही अगला; रविवार 22:00 IST के बाद कुछ नया नहीं भेजना। बोट का वोट (कौन से बॉक्स गिने जाएँ) मालिक की हाँ के बिना नहीं बदलना।

**ऑडिट से मिली बातें (12 Dec):**
- वॉचलिस्ट के बॉक्स फ़ोन ख़ुद गिनता था (फ़ोन के अपने नंबर पहले), बोट वाले नंबर नहीं। बैज "तेज़ी 100%" स्कैनर स्कोर था, बोट का वोट नहीं। F और M के लेबल ग़लत।
- सर्वर पर न्यूज़ और 9:20 OI लॉक चलते थे पर बोट उन्हें इस्तेमाल नहीं करता।
- **M कभी गिना नहीं गया:** सर्वर की M पंक्ति में सिर्फ़ h30/h60 हैं, ऊपर b/s नहीं, इसलिए `box_confidence` उसे छोड़ देता है। असल वोट T, C, F, O से बनता है और चारों चाहिए; जिन नामों में F (2 नाम) या O (1 नाम) खाली है उन पर बॉक्स-वोट कभी नहीं बनता। यह मालिक को बताना है, अपने-आप नहीं बदलना। O/M वोट में रहें या नहीं — फ़ैसला सोमवार की टेप से हर बॉक्स की सटीकता देखकर।

**प्रगति:**
- [x] सर्वर 1 — B541 8a40da0: `/clone-v2/snapshot/boxes` की हर पंक्ति में `V` (बॉक्स वोट d/p/n), `FV` (5m फ़िल्टर वोट), `S` (शैडो, on = 70 या ज़्यादा); ऊपर `vote_boxes`, `shadow_w`, `shadow_min`। बंद-स्विच `BOTKING_BOX_VOTE_FIELDS=0`। CI हरी।
- [x] सर्वर 2 — B542 d688ff5: न्यूज़ लाना बंद (runner `NEWS_ON`), टेबल में N नहीं। बंद-स्विच उल्टा: `BOTKING_NEWS=1` से वापस।
- [x] सर्वर 3 — B543 502ec50: 9:15/9:20/9:25 OI लॉक, OI टाइमलाइन, 12/18-फ़िल्टर लॉक बंद; रिपोर्ट में उनकी लाइनें भी नहीं। `BOTKING_920_LOCKS=1` से वापस।
- [x] सर्वर 4 — B544 d4877b1: डॉक्टर की "टोकन UNVERIFIED" झूठी चेतावनी — असली कारण: कीपर (B531) `/etc/bot-king/dhan-expiry.json` लिखता है, पर गेटवे पुरानी नक़ल `dhan-expiry-view.json` पढ़ता था जो अब ताज़ा नहीं होती। अब `/clone-v2/renewal-health` कीपर की ताज़ा Dhan-जाँच (`dhan-token-health.json`, 45 मिनट तक) से VALID कहता है; फ़ोन का अनुबंध वही। बंद-स्विच `BOTKING_RENEWAL_FROM_KEEPER=0`।
- [x] B545 bcd2ad1: चाल का इतिहास सर्वर पर 60 दिन (`BOTKING_MH_KEEP`, पहले 20), endpoint सारे दिन भेजता है (पहले 10; `BOTKING_MH_SEND=10` से पुराना)।
- [x] B546 25229ba: सर्वर रिपोर्ट में "बोट-वोट वाले नाम: X/54 • असल में गिने बॉक्स: T,C,F,O • वोट नहीं: नाम(खाली बॉक्स)"।
- CI: d4877b1 पर एक टेस्ट फेल (`test_v3_b268_server_store` पुराना न्यूज़-रंग मानता था) — टेस्ट में `NEWS_ON=True` करके ठीक किया, अगले कमिट में।
- [x] B546b/c 16193bb, 4e8b60b: पुराने टेस्ट नए बंद-स्विच के साथ; CI हरी (4e8b60b)।
- [x] OTA 1 — B547 (इसी कमिट में): वॉचलिस्ट का बॉक्स-कार्ड अब सिर्फ़ सर्वर का बोट-वोट: T C F O (गिने जाते) + M ("वोट में नहीं") + S शैडो (70+ = वोट हाँ); खाली बॉक्स का कारण; बैज/पट्टी/गिनती = `V`। वॉचलिस्ट ऊपर "X/54 नाम सर्वर-पंक्ति से जुड़े • Y पर वोट बनता • वोट नहीं: नाम(F खाली)"। `move_hist_block` सारे दिन, तारीख़ों की पंक्ति बग़ल में स्क्रॉल (लेबल स्थिर)। फ़ोन move-history लिमिट 1 MB। फ़ोन स्कैन, 3m वार्मअप, फ़ोन न्यूज़ बंद; डॉक्टर इनसे जुड़ी चेतावनियाँ (स्कैनर कैंडल इतिहास, स्कैनर फ़ेच फेल, WATCHLIST_SIGNAL_CACHE) अब नहीं देता। बंद-स्विच (prefs): `bot_boxes=False` (पुराने चिप), `phone_scan=True`, `phone_news=True`। टेस्ट `tests/test_v3_b547_watch_bot_boxes.py`; पुराने टेस्ट इन prefs के साथ पुराना रास्ता जाँचते हैं।
- [ ] अभी नहीं बदला (मालिक की हाँ चाहिए): सर्वर का M बॉक्स वोट में कभी नहीं गिना जाता (उसमें सिर्फ़ h30/h60 है), असल वोट T,C,F,O के 4/4 से; F या O खाली हो तो उस नाम पर वोट नहीं बनता। O/M का फ़ैसला सोमवार की टेप से।
- [x] B547 की CI (9a7a111) शार्ड 0 में लाल: 47 टेस्ट `ImportError CloneV2Gateway` — सर्वर टेस्ट `backend/` को sys.path में आगे रखते हैं और `backend/clone_v2_gateway.py` फ़ोन वाले `src/clone_v2_gateway.py` से टकराता है; नई टेस्ट फ़ाइल से शार्ड बँटवारा खिसका तो दिखा। सुधार B548 में: `tests/test_audit.py` का `start()` पहले `src/` को आगे रखता है और backend से आए हमनाम मॉड्यूल हटाता है। B547 का OTA इसलिए नहीं बना; B548 की हरी CI दोनों को एक साथ OTA में ले जाएगी।
- [x] OTA 2 — B548 (इसी कमिट में): हल्का होम (ऊपर पट्टी, चल रहे/प्रतीक्षा सौदे, डॉक्टर पट्टी, सूचनाएँ, मार्केट बोर्ड, पिक बोर्ड — बस)। नया "रिपोर्ट" टैब (पेज 6) Options की जगह: "पूरी रिपोर्ट कॉपी करें" + बंद हिस्से: हिसाब, सौदे और ऑर्डर, मार्केट जाँच, ट्रैक तुलना/ऑटो-बोट, सर्वर (पीछे क्या हुआ), डॉक्टर, शैडो जाँच। Options पेज कोड में है (शेयर पर टैप से खुलता है), टैब छिपा। सेटिंग्स से डॉक्टर हटा (रिपोर्ट में), ऑटो-बोट सेटिंग सेटिंग्स में बंद टाइल में। M लेजर लाइनें और "Changes while you were away" हटे; 9:20 कार्ड होम से हटे। नया इंस्टॉल/सर्वर से न जुड़ा हो तो सेटिंग्स में सबसे ऊपर "मोबाइल + पिन से जुड़ें"। बंद-स्विच: prefs `light_layout=False` (पूरा पुराना लेआउट), `show_options=True` (Options टैब)। टेस्ट `tests/test_v3_b548_reports_tab.py`।
- [x] जाँच: B548 की CI हरी, OTA 12 Dec 20:11 IST (नीचे देखें)।
- [x] आख़िरी: नया APK 2.4.0 — बना और 12 Dec 22:11 पर इंस्टॉल हुआ (नीचे B550 देखें)।
- **B548 CI हरी**, OTA 12 Dec 20:11 IST बना; मालिक के फ़ोन पर 20:17 लगा (कोड 1182, sha b41a0fd)।
- **B549 (12 Dec रात, OTA 3 + सर्वर) — OTA के बाद की जाँच से:**
  - BAJAJ-AUTO का F खाली था: Dhan की सूची में नाम `BAJAJ-AUTO-Dec2026-FUT` को "BAJAJ" पढ़ा जाता था, इसलिए उसका फ़्यूचर और शेयर-ऑप्शन कभी नहीं मिला (वोट और सौदा दोनों बंद)। अब पूरा नाम (`fno_name`); सूची एक बार दोबारा पढ़ी जाती है। बंद-स्विच `BOTKING_FNO_HYPHEN_NAMES=0`।
  - TMCV का F और O खाली: Dhan सूची में TMCV के फ़्यूचर/ऑप्शन नहीं मिलते (कोड सही) — इसका 4-बॉक्स वोट नहीं बन सकता; बदलने लायक नाम।
  - बाहर वाले नाम (TECHM, SHRIRAMFIN, HEROMOTOCO, TRENT, GRASIM, 17 Dec तक): सौदा पहले से रुका था (B537 प्रवेश-जाँच)। नया: पूल की 8 जगहों में से कोई नहीं लेते (`BOTKING_BENCH_POOL=0` पुराना), रात के A-सूची लॉग/रिपोर्ट में "(बाहर)" लिखा।
  - जिसका वोट नहीं बनता (4 से कम बॉक्स, जैसे TMCV) उसे पूल में नई जगह नहीं — सिर्फ़ जब बॉक्स-टेबल भरी हो (कम से कम 10 नाम पूरे) (`BOTKING_POOL_NEED_VOTE=0` पुराना)। रिपोर्ट में "वोट नहीं बनता (पूल में नहीं)"।
  - डॉक्टर की 2 सावधानियाँ (20:45 रिपोर्ट): "ऑप्शन संदर्भ खाली" (Options पेज छिपा है, चेन सर्वर पर — अब ठीक में) और "WATCHLIST_SIGNAL_CACHE" (फ़ोन-स्कैन बंद है, error-report पंक्ति से भी आती थी — अब ठीक में)।
  - वॉचलिस्ट कार्ड घना (prefs `compact_watch=False` पुराना): नाम एक पंक्ति (छोटा फ़ॉन्ट, ज़रूरत पर …), "सर्वर डेटा" भराव हटा, पतली fold-पंक्ति "T C F O M S • चाल", कम padding।
  - "पूरी रिपोर्ट कॉपी": तीनों सर्वर रिपोर्ट की एक जैसी पंक्तियाँ एक ही बार (पहले 131k अक्षर, 3 गुना वही); शैडो खाली हो तो सर्वर से लाकर।
  - बोट का वोट नहीं बदला (गिने बॉक्स अब भी T,C,F,O, चारों ज़रूरी; M और S वोट में नहीं)।
  - बाकी: 2027 की NSE छुट्टी सूची फ़ोन के कैलेंडर में नहीं — 1 जनवरी से पहले आधिकारिक सूची आते ही जोड़नी है।
### B550 (12 Dec रात, मालिक की हाँ: "हाँ, सर्वर पर रखें") • नया APK 2.4.0
- APK 2.4.0 (versionCode 400, वही पैकेज com.botking.v3master.bot_king_master, वही मालिक-चाबी): अब तक के सारे OTA अंदर। वर्कफ़्लो `.github/workflows/v3-b550-master-apk.yml` — उसी SHA पर B3 गेट हरा होने का इंतज़ार, फिर बनाना, साइन, रिलीज़ `master-v2.4.0`।
- ऐप खुद दोबारा खुलना: `flutter_ext/botking_installer` में Android हिस्सा (Java प्लगइन + ":phoenix" प्रोसेस वाली छोटी activity) — पुराना प्रोसेस बंद, ऐप नए सिरे से खुलता है। Python: `v3_native.restart_ok` (2.4.0+), `app_restart` पहले खुद-खुलना आज़माता है फिर पुराना बंद-करना। नया OTA तैयार हो और ऐप पीछे से लौटे (पहले 1 मिनट नहीं, हर OTA पर एक बार) तो खुद दोबारा खुलता है (`ota_resume_apply`)। Android पीछे से activity नहीं खोलने देता, इसलिए सिर्फ़ लौटने या बटन पर।
- फ़ोन की सेटिंग्स सर्वर पर: `backend/app_prefs.py` + रूट GET/POST `/clone-v2/app/prefs` (फ़ाइल app-prefs.json, निजी फ़ोल्डर); फ़ोन `src/v3_prefs_sync.py` + `prefs_sync_loop` (हर 60 से., सिर्फ़ master)। नाम में key/token/secret/pass/pin/ssk/totp/access/api_url/client/pairing/cookie/auth वाली और "_" से शुरू वाली चीज़ें कभी नहीं जातीं (फ़ोन और सर्वर दोनों तरफ़)। नया इंस्टॉल: लॉगिन के बाद पहली बार सर्वर से सेटिंग्स लेकर `_prefs_sync_done` लगाता है और एक बार खुद दोबारा खुलता है। पुराना फ़ोन (OTA): सर्वर खाली → निशान लगाकर अपलोड शुरू। "ऐप अपडेट" टाइल में लाइन "सेटिंग्स सर्वर पर रखी: समय"।
- साफ़ इंस्टॉल से पहले: पुराना ऐप एक बार खोलें, "ऐप अपडेट" टाइल में "सेटिंग्स सर्वर पर रखी" दिखे, तब हटाएँ।

**पूरा हुआ:** B550 की पहली CI (75c6d21) लाल थी; B550b (868547e) में सुधार, B3 गेट और APK वर्कफ़्लो दोनों हरे, रिलीज़ `master-v2.4.0` बनी और इंस्टॉल हुई। बाकी: 2027 की NSE छुट्टियाँ 1 जनवरी से पहले जोड़नी हैं।

### अगली सूची (12 Dec 22:16 IST, 2.4.0 इंस्टॉल के बाद)
- अगला फ़ोन अपडेट (OTA): सर्वर कंट्रोल के नतीजे का कॉपी बटन खाने के ऊपर (अभी "सब चुनें" पूरा पेज चुन लेता है, कॉपी पट्टी ऊपर छिपती है)।
- अगला APK: (1) ऐप बंद रहने पर भी सूचना (बैकग्राउंड हिस्सा + पुश नोटिफ़िकेशन) — मालिक ने हाँ कहा; (2) Android का Google बैकअप बंद करना — अभी सिर्फ़ विकल्प, मालिक ने तय नहीं किया।
- 2.4.0 इंस्टॉल: ठीक चला, सेटिंग्स 22:11 पर सर्वर पर रखी गईं; लॉगिन Google बैकअप से अपने-आप हुआ।


## 13 Dec 2026 (रविवार)

## B551 — गहरा रिकॉर्ड (13 Dec, मालिक का "जोड़ दें", सिर्फ़ दर्ज)
- नई फ़ाइल backend/deep_record.py: हर दिन एक फ़ाइल deep-YYYYMMDD.jsonl (रनटाइम फ़ोल्डर में), सीधे डिस्क पर; 2 दिन बाद gzip, 90 दिन बाद हटती है। बंद करना: BOTKING_DEEP_REC=0।
- 1) हर सौदे के प्रवेश पर पूरा माहौल: हर डिब्बे का झुकाव, हर फ़िल्टर का वोट, ADX/VIX/IV/OI, NIFTY चाल, ATR दूरी, प्रीमियम ताक़त (k=entry); निकास पर पीक/ट्रफ़ (k=exit)।
- 2) उलटा जुड़वाँ व हर शैडो बंद होने के 30 मिनट बाद स्थायी फ़ाइल में (k=twin) — अब सिर्फ़ आख़िरी 400 नहीं।
- 3) छोड़े गए संकेत: टेप में 30 मिनट बाद की चाल (o30) और छोड़ने के नए कारण-कोड (ext, benched, name_bad, dir_limit, dir_recent, flow, trend_day, ev, no_wait)।
- 4) खरीदे कॉन्ट्रैक्ट का bid/ask (Dhan chain के top_bid_price/top_ask_price) प्रवेश व निकास पर।
- 5) सौदा खुला रहते हर मिनट प्रीमियम, OI, IV, bid/ask (k=p)। OI/IV chain से है, जो हर नाम के लिए लगभग 10 मिनट में ताज़ा होती है।
- वोट, प्रवेश, निकास में कोई बदलाव नहीं। रिपोर्ट में नई लाइन "गहरा रिकॉर्ड (सिर्फ़ दर्ज, सौदे पर असर नहीं)"।


## B552 (13 Dec 2026): ARM machine caption (owner: temporary, remove later)
- `backend/arm_watch.py`: one line - "ARM मशीन मिल गई" from ~/arm-created.json, else the latest retry result (~/arm-last.json, then the newest journal line of the last 20 min). Only the latest result; nothing stored. Oracle ids hidden. Cached 60 s.
- `ops/oci_arm_retry.py`: every log line also overwrites ~/arm-last.json. Installer replaces a running copy only where one already exists (/home/opc, /home/opc/ops, runtime dir).
- Gateway `/clone-v2/paper/state` adds `arm`; app Home shows it under the Doctor strip (green when got). Server report line too.

## B553 (13 Dec 2026): data faster + fresher, no off-hours calls, coded digest (owner: "सुधार लगाएँ")
Same vote method; only data timing/freshness changes. Each part has an env switch back.
1. Off-hours: runner skips candle / futures / chain calls for a name whose data was fetched after the last trading-day 15:45 while outside 09:10-15:45 (`quiet_skip`; `BOTKING_QUIET_OFF=1` = old). Was ~220 calls / 10 min on closed days.
2. RAM: `market_flow.recent` keeps only the asked names (last 30 min), reads new bytes incrementally, parses only matching lines (was the whole 1.5 MB tail every minute, +17 MB).
3. Live F: futures candle tail kept in memory (90 bars + OI); every seconds-old WebSocket futures sample extends it by the current minute and F is recomputed with the same m_lean + build-up maths (`fut_live_update`). Gateway live futures for all names (cap 60, was 24). F and O rows now carry `t`; the newer F row wins over the minute cycle's copy.
4. Candles: history lane 0.7 s -> 0.45 s (Dhan Data 5/s; Dhan's own 429 count was 0).
5. Chains: want 20 s > open trades 15 s (was 30) > shortlist 60 s (was 90) > batch 90 s.
6. Server report: "छोटी रिपोर्ट: BK1 ..." + data-age line (F/O/candle median/p90, quote age, live futures, WS).
7. Entry gate: after confirmation, F > 60 s or O > 120 s -> bot writes fresh-want.json and decides on the next check (20 s); runner fetches that chain/futures first. Max 3 waits, then old behaviour. Missing time = no wait. `BOTKING_FRESH_GATE=0` = off. Skip code `refresh`.
8. Chain lane: next slot <= 3.5 s away is reserved and waited for (outside the lock) instead of a local 429 + 14 s sleep.
9. Deep record minute rows add `src` (tick/rest) and `sa` (seconds old) of the option price.
10. `backend/data_digest.py`: digest.json every 10 min (last line + half-hourly lines), `/clone-v2/snapshot/digest`, app Reports page button "छोटी रिपोर्ट (कोड) कॉपी" (OTA), nightly backup FILES + digest.json (installer patches it).
Tests: tests/test_v3_b553_data_speed.py (18); option-chain pacing test updated; full local suite 3072 OK.


## B554 - 13 Dec 2026 (owner: पूरी अंदरूनी जाँच सोमवार से पहले) - market-open data fixes

Audit of the whole day (09:10 data window, 09:17 bot start, 09:17-09:25 morning window for indices, 09:20 first shortlist, 14:00 premium floor 80 -> 30, 15:15 square-off) found three real breaks, all at the open:

1. Candle sweep and quote lane slept 300 s while closed, so the first open-market candle fetch could start as late as ~09:20 (Friday 11 Dec: no trade in the 09:17-09:25 morning window). Now a closed wait never runs past 09:15:02 on a trading day, and the candle loop also trusts the clock (the minute cycle's open flag lags).
2. The bot checked only the age of the boxes FILE, not of each name's candles. Rows built before the first fetch of the day (last session's candles) looked fresh. New entry guard: newest 1m candle older than 300 s -> no entry (BOTKING_LAST_BAR_MAX, 0 = off).
3. The 30-minute trend gate took the last 31 bars across days, so before 09:46 the overnight gap counted as a "clean trend". It now uses only the last bar's own session.

Unchanged: voting (T C M F O boxes, 4 of 5, filters >= 4 votes, 3 of 4 categories, thresholds), straight real trades, simple mode, 15:15 close. Tests: tests/test_v3_b554_open_audit.py; full local suite 3078 OK.


## 14 Dec 2026 (सोमवार)

## B555 - 14 Dec 2026 03:52 IST (owner: "9:30 तक सौदा नहीं होगा, 9:30 के बाद से सौदा होगा") - no new trade before 09:30

Owner looked at the deep check (before 14:00: 171 trades, 27% won, -1.44 lakh, 8 of 10 days negative; after 14:00 flat once two big single trades are left out) and chose to let today run as it is, with one change: no new trade before 09:30 IST. The 09:17-09:25 morning window takes no trade either. Data, boxes, shadows and the 15:15 close are unchanged. BOTKING_ENTRY_FROM ("" = off). The 14:00-only idea was NOT applied.


## B556 — fresh F and O after the open (owner 14 Dec 09:22, "हाँ, अभी लगाओ")

Report 09:22/09:31 IST: O median ~15.6 h old, F median ~21 min (from the 09:10 pre-open fetch) with p90 still Sunday, live=11-13.

Causes found in the code (no server log available):
- F: the 09:10 pre-open futures fetch holds Friday's bars; `fut_live_update` refuses another day, and stock_refresh dropped every
  live name that had any tail - so live names were never refreshed. Also a failed index quote call in the minute cycle aborted the
  whole minute (stock_refresh, box table, signals file all skipped).
- O: the expiry cache was keyed by the day, so on Monday every name needed an extra expiry call in the 1-per-3 s option lane (first lap
  ~2x slower, cache empty after the 04:04 restart); a 429 on that call benched the name for 5 minutes; the fast 3.3 s gap depended on the
  minute cycle's market_open copy.

Fix: live covers a name only with TODAY's tail; after 09:16 up to 8 names whose F is from an older session go first each run; a failed
index quote uses the quote table and the futures refresh runs even if the cycle fails; the nearest expiry is reused while >= today
(also from the saved chain, so it survives a restart; dropped when the chain refuses it); a 429 no longer benches a name; the fast chain
gap applies from 09:14. Digest gains cy/sf/so (seconds since the last good minute cycle / futures refresh / chain lean) and e= (last error).
No vote, threshold or trade rule changed.


## B557 — no earlier-session O counted as today's (owner 14 Dec 09:54 report)

After B556 (applied 09:50): F=290/470 (fresh), O median 975 s but p90 ~16 h (a few names still showing Sunday's 17:46 O), so=3, e=429.
The O row kept its last lean whenever a fresh chain call gave no lean (fewer than 7 listed strikes, a leg without previous OI, a refused
call), so those names kept Sunday's lean and its vote. e=429 comes from the futures lane (sr_err), not the chains (so=3 s).
Fix: during the session an O lean older than today 09:00 IST is not published (not shown, not voted); the oi loop keeps a short reason per
name; the short report adds on= (names with today's O) and ox= (up to 6 names without it, with the reason code: 7k / pOI / stk / nc /
HTTP code). Votes, thresholds and trade rules unchanged - only stale input is withheld.


### B558 — पुलबैक के बाद एंट्री ट्रैक (14 Dec 2026 11:20, मालिक: "ओके")
- **क्यों:** मालिक का विचार — पैसा तब बनता है जब बाज़ार चढ़ता है, छोटी करेक्शन आती है, फिर चढ़ता है। 14 Dec की रिपोर्ट में "बाज़ार के साथ" पीछा करके लिए सीधे सौदे हारे (11 में 0 जीते, −5789) और उल्टे-बाज़ार वाले जीते (3 में 3, +2496)। एक दिन का नमूना है, पक्का नहीं।
- **क्या:** नया छाया ट्रैक kind `PB`। संकेत मिलने पर अंडरलाइंग का भाव नोट; वह संकेत के उल्टे 0.10% गिरे, फिर गिरावट के निचले भाव से 0.04% लौटे, तब सीधा पेपर शैडो खुलता है (वही ±5%, 3-मिनट कटौती, ₹25)। 20 मिनट में न हो तो विचार खत्म; नाम पर 30 मिनट में 1; दिन में ≤25।
- **असर:** सिर्फ़ रिकॉर्ड, असली सौदे और नियम नहीं बदले। सेटिंग `BOTKING_PB_DIP` / `BOTKING_PB_BOUNCE`। रिपोर्ट में "पुलबैक के बाद एंट्री" पंक्ति और स्टॉप/टारगेट ग्रिड में दिखेगा।
- **देखना:** 2–3 दिन बाद PB बनाम "सीधा तुरंत" (CS) — क्या रुकने से जीत दर और कुल बेहतर है।

### B559 — 3/5 मिनट की जल्दी कटौती बंद (14 Dec 2026 11:30, मालिक का फ़ैसला)
- **फ़ैसला:** "सौदा या तो टारगेट खाए या स्टॉप लॉस खाए, नतीजा एक तरफ़ चले।" 14 Dec की रिपोर्ट: 9 जल्दी कटौतियों में 5 में स्टॉप लगता (कटौती से बचत), 4 में नहीं — BAJAJ-AUTO 10:41 बाद में +27% तक गया। नमूना छोटा, पर एक-तरफ़ा नियम साफ़ पढ़ने में आता है।
- **बदलाव:** `BOTKING_EARLY_CUT` (डिफ़ॉल्ट बंद)। BOT_EARLY_CUT / BOT_EARLY_CUT5 असली और जुड़वाँ दोनों में बंद। सौदा अब सिर्फ़ ±5% टारगेट/स्टॉप या 15:15 स्क्वेयर-ऑफ़ पर खत्म। वापस लाना: env `BOTKING_EARLY_CUT=1`।
- **अभी बाकी, मालिक से पूछना:** +3% पर स्टॉप एंट्री-भाव पर (B534 का BE) अब भी चालू है; पैसे के बहाव का पलटना (_flow_step) और समय-स्टॉप का नियम भी। ये "सिर्फ़ टारगेट/स्टॉप" से अलग हैं — मालिक तय करें।
- **देखना:** कटौती हटने के बाद हारे सौदों का औसत नुकसान और 5% स्टॉप की संख्या।

### B560 — असली सौदे का "सादा जुड़वाँ" (14 Dec 2026 11:40, मालिक: "हाँ")
- **क्यों:** B559 के बाद भी +3% पर स्टॉप एंट्री-भाव पर (B534 BE) और पैसे-के-बहाव वाला निकास चालू हैं। इन्हें बिना डेटा हटाना ठीक नहीं; पहले असर नापना है।
- **क्या:** हर असली सीधा/उल्टा सौदा खुलते ही उसी कॉन्ट्रैक्ट पर kind `AP` पेपर जुड़वाँ खुलता है — सिर्फ़ ±5% स्टॉप/टारगेट, 15:15 स्क्वेयर-ऑफ़, ₹25; BE और बहाव-निकास नहीं। रिपोर्ट के "चार चाल की तुलना" में "असली का सादा जुड़वाँ" पंक्ति।
- **पढ़ना:** असली (AS) बनाम AP — AP बेहतर तो BE/बहाव नुकसान कर रहे हैं; AS बेहतर तो बचा रहे हैं। 2–3 दिन बाद मालिक के साथ तय। असली नियम अभी वही। (एंट्री-टिक असली भराव से थोड़ा अलग हो सकता है।)

### B561 — "प्लान नहीं मिला" से सौदा न रुके (14 Dec 2026 13:40, मालिक: "11:35 के बाद कोई नया सौदा नहीं")
- **जाँच (13:26 रिपोर्ट):** 11:27 BANKNIFTY के बाद कोई असली सौदा नहीं। BAJAJFINSV, HINDUNILVR, BEL, COALINDIA, DRREDDY आदि में वर्ग 3/4 और फ़िल्टर 100% होते हुए भी "प्लान नहीं मिला: सलाह के लिए कैंडल या दैनिक इतिहास अभी कम है"। और कई नामों में "भरोसा कम: बॉक्स 52–58% (चाहिए 60)"।
- **कारण:** सिंपल मोड में सलाहकार का स्तर/समय इस्तेमाल ही नहीं होता (प्लान सीधे NOW, ±5% तय), फिर भी सलाहकार का इतिहास कम होने पर नाम छूट जाता था। पूल हर 2–3 मिनट में नाम बदलता है, नए नामों का इतिहास कम रहता है; Dhan 429 cooldown से इतिहास भी देर से आता है।
- **बदलाव:** `BOTKING_PLAN_FALLBACK` (डिफ़ॉल्ट चालू): सिंपल मोड में ऐसा प्लान-फ़ेल होने पर लाइव प्रीमियम से सौदा; VWAP-दूरी जाँच (B535) तब छूटती है (ext नहीं)। lot tier में agree 0 मानकर आधार लॉट। बंद करने के लिए env `=0`।
- **देखना:** इसके बाद के सौदे — कितने नए बने, "fallback" वाले सौदों की जीत दर बाकी से कैसी।
