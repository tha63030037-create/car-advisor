# -*- coding: utf-8 -*-
"""Values confirmed on 16 Dec 2026, each with the source that states it (see verify_specs_2026_12_16.py).
CONFLICTS lists what the sources contradict or could not settle; those values were not changed."""
F = {}
C = []  # conflicts / notes for report
F[39] = {"price": (699000, "headlightmag.com/?p=306390 (official price CX-3 Essential MY2025, 3 Jul 2025): 2.0 Prime 699,000"),
         "airbags": (2, "headlightmag.com/?p=306390: 2.0 Prime 'ถุงลมนิรภัย 2 ตำแหน่ง' (front only; 6 from Ultra Plus)"),
         "horsepower": (156, "headlightmag.com/?p=306390: 2.0 SKYACTIV-G 156 hp"),
         "warranty": (3, 100000, "headlightmag.com/?p=306390: 'รับประกันคุณภาพตัวรถ 3 ปี หรือ 100,000 กิโลเมตร'")}
C.append("39 Mazda CX-3: app said 6 airbags / warranty 5 yr; source for 2.0 Prime says 2 airbags / 3 yr 100,000 km")
F[44] = {"price": (762000, "9carthai.com/mazda-price/ (updated 7 Oct 2026): BT-50 Freestyle Cab Hi-Racer 2.2 XS 6MT 762,000")}
C.append("44 Mazda BT-50: price trim is the 2.2 Freestyle Cab, but app horsepower 190 is the 3.0 engine figure (check)")
C.append("42 Mazda CX-8: app 1,549,000; 9carthai.com/mazda-price/ (7 Oct 2026) 2.5 S 1,499,000 — not changed (not official, need 2nd source)")
C.append("45 Mazda MX-5: app 2,905,000; 9carthai.com/mazda-price/ (7 Oct 2026) 2.0 RF 2,820,000; checkraka.com/car/mazda/ 2.0 RF 3,029,000 — sources disagree, left unverified")
F[65] = {"price": (825000, "headlightmag.com/?p=329588 (official price XL7 MY2026): 1.5 GLX Hybrid list 825,000 (special price 799,000)"),
         "horsepower": (105, "headlightmag.com/?p=329588: 105 PS @ 6,000 rpm"),
         "airbags": (2, "headlightmag.com/?p=329588: 'ถุงลมนิรภัยคู่หน้า 2 ตำแหน่ง'")}
C.append("65 Suzuki XL7: app showed 799,000 which is the special (promo) price; regular list price is 825,000")
MGB = "mg-upload.sgp1.cdn.digitaloceanspaces.com/5aa12f8b44d329aab89da767c8836c01.pdf (MG URBAN brochure, linked from mgcars.com/th/cars/mg-urban, read 16 Dec 2026)"
F[146] = {"price": (579900, "mgcars.com/th (official, read 16 Dec 2026): MG URBAN from 579,900"),
          "horsepower": (150, "STANDARD 150 hp (110 kW): " + MGB),
          "warranty": (4, 120000, "'WARRANTY 4 YEARS / 120,000 KM': " + MGB)}
C.append("146 MG URBAN: app had 136 hp / warranty 5 yr; official brochure 150 hp / 4 yr 120,000 km. Airbags: brochure says 7 for the range, per-trim count unclear, left unverified. 9carthai lists 529,900 (old) vs official 579,900")
F[79] = {"price": (1299000, "mgcars.com/th (official, read 16 Dec 2026): NEW MG HS PHEV from 1,299,000")}
F[80] = {"price": (769000, "mgcars.com/th (official, read 16 Dec 2026): NEW MG EXTENDER DC from 769,000; DC D GRAND MT 769,000 per 9carthai.com/mg-price (15 Dec 2026)")}
F[116] = {"price": (1399000, "mgcars.com/th (official, read 16 Dec 2026): NEW MG MAXUS 7 MY2027 from 1,399,000")}
C.append("116 MG Maxus 7: official 1,399,000 (MY2027); 9carthai.com/mg-price lists 1,349,900 — official used")
C.append("145 MG IM5: official mgcars.com/th 1,549,900 (matches app); 9carthai.com 1,449,900")
F[145] = {"horsepower": (407, "headlightmag.com/?p=333751 (official price MG IM5, 24 Mar 2026): Premium Long Range RWD 300 kW / 407 hp"),
          "airbags": (6, "headlightmag.com/?p=333751: 'ถุงลมนิรภัย 6 ตำแหน่ง'")}
F[191] = {"horsepower": (295, "headlightmag.com/?p=313689 (official price MG IM6, 22 Aug 2025): Premium RWD 217 kW / 295 hp"),
          "airbags": (6, "headlightmag.com/?p=313689: 'ถุงลมนิรภัย 6 ตำแหน่ง'"),
          "warranty": (5, 160000, "headlightmag.com/?p=313689: 'รับประกันคุณภาพรถยนต์ Warranty 5 ปี หรือ 160,000 กิโลเมตร'")}
C.append("191 MG IM6: app warranty 8 yr; official-price article says 5 yr / 160,000 km (battery/motor lifetime)")
F[99] = {"price": (889000, "checkraka.com/car/ford/Ranger/1461847/ (Ranger Double Cab XL+ 2.0L Turbo HR 10AT, MY2026): 889,000, 170 hp")}
F[129] = {"price": (1199000, "honda.co.th/en1 (official, read 16 Dec 2026): 'ราคาเริ่มต้น 1,199,000 บาท'"),
          "horsepower": (204, "honda.co.th/en1/specification (official): 150 kW (204 PS)")}
F[224] = {"price": (1429000, "honda.co.th/en2 (official, read 16 Dec 2026): 'ราคาเริ่มต้น 1,429,000 บาท'"),
          "horsepower": (204, "honda.co.th/en2/specification (official): 150 (204) PS")}
F[225] = {"price": (1889000, "honda.co.th/avancier (official, read 16 Dec 2026): RS 4WD 'ราคาเริ่มต้น 1,889,000 บาท'"),
          "horsepower": (212, "honda.co.th/avancier/specification (official): system power 212 PS (engine 144 PS + motors)"),
          "consumption": ("21.7 km/l", "honda.co.th/avancier (official): 'อัตราประหยัดน้ำมันสูงสุด 21.7 กม./ลิตร' (UN R101)")}
F[188] = {"price": (1780000, "honda.co.th/wrv model list (official, read 16 Dec 2026): STEP WGN e:HEV starting 1,780,000")}
C.append("33 Honda WR-V: no current Honda Thailand price found (WR-V and BR-V are not in honda.co.th's model price list read 16 Dec 2026); last official price 799,000 is from Mar 2023 (headlightmag.com/?p=210186), which also gives warranty 3 yr/100,000 km and front+side airbags only (no curtain) on SV; app shows 4 airbags, 5 yr/150,000 km. Check whether WR-V is still on sale")
C.append("129 Honda e:N1 / 224 e:N2: official pages give only battery & EV drive warranty 8 yr/160,000 km; vehicle warranty, airbags, consumption not stated (catalogue PDFs are images)")
F[134] = {"horsepower": (105, "headlightmag.com/?p=317467 (official price Suzuki Fronx, 25 Sep 2025): GL 1.5 4AT 689,000, '105 แรงม้า (PS) ที่ 6,000 รอบ/นาที'"),
          "airbags": (6, "headlightmag.com/?p=317467: GL 'ถุงลมนิรภัย SRS 6 ตำแหน่ง'")}
C.append("134 Suzuki Fronx: warranty and fuel consumption not in official-price article (only mild-hybrid battery 5 yr); still unverified")
F[126] = {"airbags": (8, "headlightmag.com/?p=322458 (official price bZ4X minorchange, 7 Nov 2025): 'ถุงลมนิรภัย 8 ตำแหน่ง'"),
          "horsepower": (224, "headlightmag.com/?p=322458: bZ4X FWD 1,529,000 '165 กิโลวัตต์ หรือ 224 แรงม้า (PS)'")}
C.append("126 Toyota bZ4X: app had 7 airbags / 221 hp; source 8 airbags / 224 PS. Only battery warranty (8 yr/160,000 km) stated; vehicle warranty still unverified")
F[127] = {"horsepower": (166, "headlightmag.com/?p=354851 (official price Land Cruiser FJ, 7 Sep 2026): 2.7 6AT 4WD 1,289,000, '166 แรงม้า (PS) ที่ 5,200 รอบ/นาที'")}
C.append("127 Toyota Land Cruiser FJ: source lists airbag types (front, front side, curtain, driver knee) but no count, and 5 yr/150,000 km only as a time-limited extended-warranty offer; both left unverified")
F[128] = {"horsepower": (204, "headlightmag.com/?p=323076 (official price Hilux TRAVO Double Cab, 10 Nov 2025): Prerunner 2.8 Smart 6MT 895,000, 204 PS @ 3,400 rpm"),
          "airbags": (3, "headlightmag.com/?p=323076: 'ถุงลมนิรภัย 3 ตำแหน่ง' (dual front + driver knee)"),
          "warranty": (3, 100000, "headlightmag.com/?p=323076: 'รับประกันคุณภาพตัวรถ 3 ปี หรือ 100,000 กิโลเมตร'")}
C.append("128 Toyota Hilux Travo: app had 7 airbags / 5 yr 150,000 km; official-price article says 3 airbags / 3 yr 100,000 km")
F[187] = {"horsepower": (196, "headlightmag.com/?p=323008 (official price Hilux TRAVO-e, 10 Nov 2025): 4TREX AWD 1,491,000, '144 กิโลวัตต์ หรือ 196 แรงม้า (PS)'"),
          "airbags": (7, "headlightmag.com/?p=323008: 'ถุงลมนิรภัย 7 ตำแหน่ง'"),
          "warranty": (5, 150000, "headlightmag.com/?p=323008: 'รับประกันคุณภาพตัวรถ 5 ปี หรือ 150,000 กิโลเมตร' (HV battery 8 yr/160,000 km)")}
F[132] = {"horsepower": (116, "headlightmag.com/?p=362554 (official price XForce HEV MY2026, 25 Nov 2026): Ignite 899,000, 1.6 Hybrid 116 hp"),
          "airbags": (6, "headlightmag.com/?p=362554: 'ถุงลมนิรภัย 6 ตำแหน่ง'"),
          "warranty": (5, 100000, "headlightmag.com/?p=362554: 'รับประกันคุณภาพตัวรถ Warranty 5 ปี หรือ 100,000 กิโลเมตร'")}
C.append("132 Mitsubishi Xforce HEV: app warranty 7 yr; official-price article 5 yr/100,000 km")
F[206] = {"price": (888000, "headlightmag.com/?p=359859 (official price D-Max Hi-Lander MY2027, 22 Oct 2026): 4-door Hi-Lander L 2.2 Turbo 6MT 888,000"),
          "horsepower": (163, "headlightmag.com/?p=359859: 2.2 Turbo 'กำลังสูงสุด 163 แรงม้า'"),
          "airbags": (6, "headlightmag.com/?p=359859: 'ถุงลมนิรภัย 6 ตำแหน่ง'"),
          "warranty": (3, 100000, "headlightmag.com/?p=359859: 'รับประกันตัวรถ Warranty นาน 3 ปี หรือ 100,000 กิโลเมตร'")}
C.append("206 Isuzu D-Max Hi-Lander: app had 7 airbags; MY2027 official-price article 6")
F[207] = {"horsepower": (190, "headlightmag.com/?p=333850 (official price D-Max EV, 17 Mar 2026): AWD 1,591,000, '140 กิโลวัตต์ หรือ 190 แรงม้า'"),
          "airbags": (6, "headlightmag.com/?p=333850: 'ถุงลมนิรภัย 6 ตำแหน่ง'")}
C.append("207 Isuzu D-Max EV: app had 7 airbags; source 6. Vehicle warranty not stated (only a 5 yr/100,000 km service package)")
F[270] = {"airbags": (2, "headlightmag.com/?p=320408 (official price D-Max CAB4, 21 Oct 2025): 2.2 S 6MT 'ถุงลมนิรภัยคู่หน้า 2 ตำแหน่ง'")}
C.append("270 Isuzu D-Max Cab4: app price 752,000; latest official-price article found (Oct 2025) says 749,000 — not changed")
F[138] = {"horsepower": (75, "headlightmag.com/?p=335083 (official price BYD Atto 1, 23 Mar 2026): Dynamic 429,900, 'กำลังสูงสุด 75 แรงม้า (PS)'")}
C.append("138 BYD Atto 1: airbags listed by type (front pair + curtain) without a count; warranty not stated; left unverified")
F[140] = {"horsepower": (218, "headlightmag.com/?p=331181 (official price Seal 5 DM-i, 24 Feb 2026): '160 กิโลวัตต์ หรือ 218 แรงม้า (PS)'"),
          "airbags": (6, "headlightmag.com/?p=331181: Standard 'ถุงลมนิรภัย 6 ตำแหน่ง'")}
F[142] = {"horsepower": (129, "headlightmag.com/?p=348243 (official price BYD Seal 6, 13 Jul 2026): Seal 6 Standard 799,900, '95 กิโลวัตต์ หรือ 129 แรงม้า (PS)' (218 PS is the Premium 949,900)"),
          "airbags": (6, "headlightmag.com/?p=348243: Standard 'ถุงลมนิรภัย 6 ตำแหน่ง'")}
C.append("142 BYD Seal 6: app showed 218 hp with the 799,900 Standard price; 218 PS is the Premium trim, Standard is 129 PS")
C.append("141 BYD Sealion 5 DM-i: app price 699,900; autospinn.com/2026/03/byd-price-updated-148444 (24 Mar 2026) lists Dynamic 759,900 — needs official check")
F[141] = {"horsepower": (210, "headlightmag.com/?p=333753 (official price BYD Sealion 5 DM-i, 12 Jul 2026): Standard 699,900, system '155 กิโลวัตต์ หรือ 210 แรงม้า (PS)'"),
          "airbags": (6, "headlightmag.com/?p=333753: Standard 'ถุงลมนิรภัย 6 ตำแหน่ง'")}
C[-1] = "141 BYD Sealion 5 DM-i: 699,900 is the Standard trim (headlightmag.com/?p=333753, Jul 2026), but car250.com/byd-sealion-5-dm-i-2026-11-2.html (Dec 2026) lists only Dynamic 759,900 (promo 639,900) and Premium — Standard may have left the range"
C.append("139 BYD Atto 2: power given only as 130 kW and airbags only by type (autospinn.com, Apr 2026); left unverified rather than converting")
BMWPL = "bmw.co.th/en/topics/price-list.html (official suggested retail price incl. VAT, 'effective from today – 31 December 2026', read 16 Dec 2026)"
F[267] = {"price": (6679000, "XM 50e (Shadow Line) 6,679,000: " + BMWPL)}
F[266] = {"price": (6569000, "The New BMW M2 M xDrive 6,569,000: " + BMWPL)}
F[264] = {"price": (6549000, "740d M Sport 6,549,000 (the only 7 Series petrol/diesel/PHEV trim listed; no 750e): " + BMWPL)}
F[165] = {"price": (2279000, "X1 sDrive20i M Sport 2,279,000 (2,399,000 is the price with the BSI Standard package): " + BMWPL)}
C.append("165 BMW X1: app used 2,399,000 = price incl. BSI service package; other BMWs use the base price, so changed to base 2,279,000")
C.append("264 BMW 7 Series: note said 750e but official list only has 740d M Sport 6,549,000 (app hp 300 / diesel fit the 740d)")
C.append("168 BMW iX3: app 3,459,000 (50 xDrive); official list 16 Dec 2026 has only iX3 40L xDrive M Sport 2,959,000 — a different trim (374 PS). Needs your decision which to show")
C.append("261 BMW Z4: not on the official BMW Thailand price list read 16 Dec 2026 — may no longer be sold")
F[250] = {"price": (799000, "car250.com/gwm-poer-sahar-new-2025.html (29 Nov 2025): PRO 2WD 799,000 'ราคาแนะนำพิเศษช่วงเปิดตัว' (launch price; autospinn.com/2025/11/new-gwm-poer-sahar-diesel-146461 shows it reduced from 849,000)"),
          "horsepower": (184, "car250.com/gwm-poer-sahar-new-2025.html and autospinn.com/2025/11/new-gwm-poer-sahar-diesel-146461: '135 กิโลวัตต์ หรือ 184 แรงม้า ที่ 3,600 รอบต่อนาที'"),
          "airbags": (6, "car250.com/gwm-poer-sahar-new-2025.html: 'ถุงลมนิรภัย 6 จุด'; autospinn: 'ถุงลมนิรภัย 6 ตำแหน่ง'"),
          "consumption": ("14 km/l", "autospinn.com/2025/11/new-gwm-poer-sahar-diesel-146461: 2WD 'เฉลี่ย 14 กม./ล.'"),
          "warranty": (5, 150000, "car250.com/gwm-poer-sahar-new-2025.html: 'รับประกันคุณภาพตัวรถ 5 ปี หรือ 150,000 กม.' (engine 8 yr/1,000,000 km)")}
C.append("250 GWM Poer Sahar Diesel: 799,000 is the PRO 2WD launch price (regular said to be 849,000); the old note cited 899,000 which is the ULTRA 2WD")
C.append("172 MINI Cooper SE / 230 Countryman / 231 Cooper S: official MINI price sheet (Mar–Apr 2026 promotion, mini.co.th) lists Cooper SE Classic 1,425,000 (1,555,000 with MSI) vs app 1,699,000, Countryman S ALL4 Hightrim 2,669,000 (2,799,000 with MSI) vs app 2,599,000; the PDF text is scrambled so not changed")
VCT = "Volvo Car Thailand retail price sheet V20260401 (azure-eu-assets.contentstack.com/.../VCT_Product_Retail_Price_2026_-_V20260401.pdf, linked from volvocars.com/th, read 16 Dec 2026)"
VW = "'Volvo Warranty for 3 years or 100,000 kilometers' (HV battery 8 yr/160,000 km): " + VCT
F[102] = {"price": (3390000, "XC60 Ultra T8 Plug-in Hybrid Bright MY2026 3,390,000: " + VCT), "warranty": (3, 100000, VW)}
F[227] = {"price": (4490000, "New XC90 Ultra T8 Plug-in Hybrid Bright 4,490,000: " + VCT), "warranty": (3, 100000, VW)}
F[229] = {"price": (1990000, "EC40 Ultra Single Motor 1,990,000: " + VCT), "warranty": (3, 100000, VW)}
F[192] = {"price": (2990000, "ES90 Ultra Single Motor Extended Range 2,990,000: " + VCT), "warranty": (3, 100000, VW)}
F[228] = {"price": (4290000, "EX90 Plus Twin Motor 7 seats 4,290,000: " + VCT), "warranty": (3, 100000, VW)}
C.append("Volvo 192 ES90 / 228 EX90 / 229 EC40: app warranty 5 yr; official price sheet says 3 yr / 100,000 km")
C.append("125 Volvo EX30: not on the official Volvo Thailand price sheet V20260401 — price 1,590,000 unconfirmed")
F[122] = {"price": (1899000, "headlightmag.com/?p=348630 (official price Hyundai STARIA MY2026, 15 Jul 2026): Elite Plus 2.2 8AT 1,899,000 (Premium 1,999,000)"),
          "horsepower": (177, "headlightmag.com/?p=348630: 177 PS @ 3,800 rpm"),
          "airbags": (6, "headlightmag.com/?p=348630: 'ถุงลมนิรภัย 6 ตำแหน่ง'"),
          "warranty": (5, 150000, "headlightmag.com/?p=348630: 'การรับประกันคุณภาพรถยนต์ 5 ปี หรือ 150,000 กิโลเมตร'")}
C.append("122 Hyundai Staria: app 1,699,000; MY2026 official price (Jul 2026) starts at 1,899,000")
F[103] = {"price": (1089000, "headlightmag.com/?p=244325 (official price Peugeot 2008 DE NOUVEAU 1.2 Turbo, 28 Nov 2023; no newer official price found): 1,089,000, 130 PS, 6 airbags, warranty 3 yr/100,000 km")}
C.append("123 Kia Carnival: app shows 'Carnival Diesel EX' 2,234,000; the current official-price article (headlightmag.com/?p=318738, updated Jul 2026) lists only Carnival HEV Premium 2,499,000 / Luxury 2,699,000 — the diesel may no longer be sold")
F[100] = {"price": (1804000, "autolifethailand.tv/official-price-discount-ford-ranger-raptor-diesel-jan-2026/ (17 Jan 2026): Ranger RAPTOR Diesel 2.0 Bi-Turbo 10AT 4WD regular 1,804,000 (campaign 1,604,000, 60 units)"),
          "airbags": (7, "autolifethailand.tv/official-price-discount-ford-ranger-raptor-diesel-jan-2026/: 7 airbags (front, side, curtain, driver knee)")}
C.append("100 Ford Ranger Raptor: app 1,814,000 / 6 airbags; Jan 2026 official-price article regular 1,804,000 / 7 airbags")
C.append("221 Wuling Binguo EV Lite (369,000) and 222 Mini EV LITE (329,990): no official price found; Nov 2026 articles cover only Binguo EV Pro (429,000 regular) and Mini EV with price 'to be announced'")
F[88] = {"price": (929000, "headlightmag.com/?p=297346 (official price HAVAL H6 minorchange, 24 Mar 2025): H6 HEV PRO 929,000; same on 9carthai.com/all-new-haval-h6-price/ (updated 15 Jun 2026)"),
         "airbags": (6, "headlightmag.com/?p=297346: 'ถุงลมนิรภัย 6 ตำแหน่ง'")}
C.append("88 Haval H6 HEV: app 899,000; official-price article and Jun 2026 price list both 929,000")
C.append("87 Haval H6 (petrol turbo): no current Thai price — official/9carthai lists have only H6 HEV and PHEV; probably no longer sold")
F[89] = {"price": (799000, "autolifethailand.tv/discount-official-price-haval-jolion-sport-ultra/ (2 Mar 2024): Jolion HEV Sport regular 799,000 (769,000 was a campaign price, which 9carthai.com/haval-price/ still shows in Jun 2026)")}
C.append("113 GWM Tank 500 HEV: the Aug 2026 official-price article (headlightmag.com/?p=352924) prices only the new 3.0T diesel (from 1,669,000); the HEV has no current price")
AUDI = "Audi Thailand recommended price list effective 16 Jun 2026 (media.audi.com/is/content/audi/country/th/assets/Audi-Price-list_.pdf, read 16 Dec 2026)"
AW = "'All new Audi cars limited warranty for 5 years or up to 150,000 km' (HV battery 8 yr/160,000 km): " + AUDI
F[239] = {"price": (5099000, "Q7 TFSI e quattro S line edition one 5,099,000: " + AUDI), "warranty": (5, 150000, AW)}
F[240] = {"price": (5999000, "Q8 TFSI e quattro S line edition one 5,999,000: " + AUDI), "warranty": (5, 150000, AW)}
F[237] = {"price": (4149000, "Q5 e-hybrid quattro Tech Pro 4,149,000: " + AUDI), "warranty": (5, 150000, AW)}
F[182] = {"price": (2499000, "Q3 S line Tech Plus 2,499,000: " + AUDI), "warranty": (5, 150000, AW)}
C.append("Audi: official list says warranty 5 yr / 150,000 km; app had Q3 at 3 yr and Q5/Q7/Q8 as unlimited km")
C.append("236 Audi A5: app 3,299,000 (Apr 2025 price, A5 Sportback e-hybrid Tech Plus); Jun 2026 official list 3,599,000 — needs a check of which A5 the app means (app hp 367)")
C.append("238 Audi Q6 e-tron: not on the Jun 2026 official Audi Thailand price list (was 4,699,000 in Apr 2025)")
F[184] = {"price": (4290000, "headlightmag.com/?p=350626 (official price ALPHARD/VELLFIRE MY2026, 3 Aug 2026): Vellfire HEV Premium E-Four 4,290,000, 250 PS system, warranty 5 yr/150,000 km")}
F[111] = {"price": (999000, "autospinn.com/2026/08/riddara-rd6-my-2026-151751 (official price RD6 MY2026, 24 Aug 2026): RD6 73.9 kWh 2WD regular 999,000 (special 899,000)"),
          "warranty": (6, 150000, "autospinn.com/2026/08/riddara-rd6-my-2026-151751: vehicle 6 yr / 150,000 km (battery 8 yr/200,000 km)")}
C.append("111 Riddara RD6: app 869,000 was the 2025 price; MY2026 entry 2WD is 999,000 regular / 899,000 special. App hp 272 is from the 2025 car; MY2026 power per trim not stated")
F[204] = {"price": (729900, "headlightmag.com/?p=350920 (official price Starray EM-R, 13 Aug 2026): regular starting price 729,900 (Pro 699,900 was a launch price for the first 300 units)"),
          "warranty": (6, 160000, "headlightmag.com/?p=350920: 'รับประกันคุณภาพตัวรถ นาน 6 ปี หรือ 160,000 กม.'")}
C.append("204 Geely Starray EM-R: app 699,900 = launch price; regular 729,900. App warranty 8 yr; source 6 yr/160,000 km")
F[209] = {"price": (769000, "car250.com/omoda-4-ev-long-range-urban-23.html (2 Dec 2026): regular price 769,000 (early-bird 599,900 to 31 Dec 2026, first 4,000 units)"),
          "warranty": (8, 200000, "car250.com/omoda-4-ev-long-range-urban-23.html: vehicle 'รับประกันคุณภาพรถยนต์ 8 ปี หรือ 200,000 กม.'")}
F[251] = {"price": (2399000, "headlightmag.com/?p=361048 (official price XPENG G9L, 11 Nov 2026): G9L Ultra AWD 2,399,000, 430 kW / 585 PS, 'ถุงลมนิรภัย 10 ตำแหน่ง'")}
C.append("210 BYD Shark 6 / 214 Deepal E07 / 253 Leapmotor C10: no Thai official-price page found in this pass; prices left as they were")
F[130] = {"horsepower": (258, "headlightmag.com/?p=334948 (official price Mazda 6e, 23 Mar 2026, upd. 6 Oct 2026): '190 กิโลวัตต์ หรือ 258 แรงม้า (PS)'"),
          "airbags": (9, "headlightmag.com/?p=334948: 'ถุงลมนิรภัย 9 ตำแหน่ง'"),
          "warranty": (8, 160000, "headlightmag.com/?p=334948: 'รับประกันคุณภาพรถยนต์ 8 ปี หรือ 160,000 กิโลเมตร'")}
F[131] = {"horsepower": (258, "headlightmag.com/?p=358042 (official price Mazda CX-6e, 7 Oct 2026): Premium 1,259,000, '190 กิโลวัตต์ หรือ 258 แรงม้า (PS)'"),
          "airbags": (9, "headlightmag.com/?p=358042: Premium 'ถุงลมนิรภัย 9 ตำแหน่ง'")}
C.append("131 Mazda CX-6e: vehicle warranty stated only as '8 ปี' with no km figure, so left unverified. App had 7 airbags; source 9")
C.append("Mercedes-Benz (157-162, 218, 219, 243-245, 268, 269) and Lexus (174-181): no current Thai official price/spec source found in this pass (only 2022 Mercedes articles or non-Thai pages); left unverified")

FINDINGS = F
CONFLICTS = C
