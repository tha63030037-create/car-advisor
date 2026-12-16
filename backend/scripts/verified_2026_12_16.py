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

FINDINGS = F
CONFLICTS = C
