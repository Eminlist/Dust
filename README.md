<!--SAY-->
## Nömrə sayı (gizli bazada)

| Operator | Nömrə | Fayl |
|---|---|---|
| Bakcell | 6 914 656 | 170 |
| Nar | 3 669 592 | 114 |

**CƏMİ: 10 584 248**

Yenilənib: 26.12.2026 00:01 (Bakı vaxtı)
<!--/SAY-->

# Dust — nömrə bazası skriptləri

Bu açıq repoda yalnız skriptlər işləyir (GitHub Actions açıq repoda pulsuzdur). Nömrələrin özü **gizli** `Eminlist/Nomrem` reposunun `DB/` qovluğuna yazılır, burada heç bir nömrə saxlanmır.

- Yazmaq üçün açar: Dust → Settings → Secrets and variables → Actions → `DB_TOKEN` (fine-grained token, yalnız Nomrem, Contents: Read and write). Açarın vaxtı bitəndə eyni adla yenisini qoy.
- Baza reposunun adı workflow-larda `DB_REPO: Eminlist/Nomrem` sətrindədir.
- Bakcell-in artımlı indeksi Nomrem-də `.index/bakcell_sade_index.json.gz` faylındadır.


| Qovluq (Dust) | Operator | Skript | Nəticə (gizli Nomrem-də) |
|---|---|---|---|
| `Bakcell/` | Bakcell | `Bakcell/bakcell.py` | `DB/Bakcell/` |
| `Nar/` | Nar | `Nar/nar.py` | `DB/Nar/` |

Nömrələr yalnız `DB/` qovluğundadır. Hamısı özü başlayır (Bakı vaxtı): **qiymətli (premium) nömrələr hər saat** (Bakcell `:10`, Nar `:12`), **Bakcell adi nömrələr gündə 3 dəfə** (04:30, 12:30, 20:30), **Nar adi nömrələr gündə 2 dəfə** (07:30, 19:30). Premium run-lar bir neçə dəqiqə çəkir və adi run-ların üstünə düşsə də bir-birini saxlamır.

**Özü davam edir:** GitHub-un 6 saatlıq iş limitinə yaxınlaşanda və ya xəta çıxanda irəliləyiş saxlanılır və workflow özünü qaldığı yerdən yenidən başladır (Bakcell: xətadan sonra 5 dəfəyə qədər, Nar: 12 dəfəyə qədər). Run-u əl ilə **Cancel** etsən, davam etmir. Əl ilə birlikdə başlatmaq üçün **Actions → Bakcell + Nar birlikdə**. Azercell üçün rəsmi açıq nömrə siyahısı tapılmadı, hələ yoxdur.

## Nar

- Mənbə: `esim.nar.az` API-sı (nar.az eSIM səhifəsinin öz API-sı). Səviyyələr API-dan oxunur: Prestige3 (500 ₼), Prestige4 (300), Prestige5 (200), Prestige6 (55), Prestige7 (30), General (adi nömrələr). API General üçün 0 ₼ verir, saytda isə 3 ₼ satılır, ona görə 3 ₼ yazılır. Saytın filtrində 1000 və 2000 ₼ də var, amma API-da indi belə nömrə yoxdur; skript hər gün siyahıda olmayan səviyyələri də yoxlayır, nömrə çıxsa ayrıca fayla yazır.
- `DB/Nar/Prestige3_500.json` … `Prestige7_30.json` — qiymətli nömrələr (ad = səviyyə, rəqəm = ₼); `Dublikat.json`.
- `DB/Nar/Simple_3/070_63.json` … — adi (General, 3 ₼) nömrələr. Qovluq adında dəqiq qiymət var (`Simple_<qiymət>`), fayl adı = prefiks və nömrənin ilk iki rəqəmi. Milyonlarla nömrə olduğu üçün bir fayla sığmır (GitHub-un 100 MB limiti).
- API-nın səhifələməsi nömrələri təkrarlayır və buraxır, ona görə skript Bakcell kimi prefiks üzrə bölür (`3******` → `33*****` ...), hər hissədə 50-dən az nömrə qalana qədər.
- Yoxlamalar: hər element öz maskasına və səviyyəsinə uyğun olmalıdır; qiymətli səviyyələr iki dəfə yığılıb müqayisə olunur; General müstəqil wildcard maskalarla çarpaz yoxlanır; siyahı 50%+ azalsa və ya hər hansı yoxlama keçməsə heç nə yazılmır, köhnə fayllar qalır.
- Qiymətli səviyyələr təxminən 1 dəqiqə çəkir. General təxminən 13 milyon nömrədir: 10 hissəyə (nömrənin ilk rəqəmi) bölünüb, hər biri ayrı runner-də (eyni anda 3), bütün run təxminən 4-6 saat.
- Sayt say vermir, ona görə satılan nömrəni tapmaq üçün hər gün bütün General nömrələrinə baxılır.
- General irəliləyişi hər 10 dəqiqədən bir saxlanılır; limitdə və ya xətada yalnız bitməyən hissələr davam etdirilir. Saytda heç nömrəsi olmayan hissə (məs. 0, 1) xəta sayılmır.
- Actions → **Nar Nömrə Skraper** → Run workflow: `premium`, `sade` (General) və ya `all`. Avtomatik: hər saat `premium`, gündə 2 dəfə `sade`. «Daxili» sahələri boş saxla.

## Bakcell

Bakcell saytından bahalı eSIM/SIM nömrələrini avtomatik toplayır.

## Lokal işə salma

```bash
pip install -r requirements.txt
playwright install chromium

# MODE: premium | sade | all
MIN_PRICE=3 MODE=all python Bakcell/bakcell.py
```

## GitHub Actions

1. Repo → **Actions** → **Bakcell Nömrə Skraper** → **Run workflow**
2. **Rejim** (`premium`, `sade`, `all`) və **Minimum qiymət** seç. Maksimum limitsizdir.
3. Nəticə `DB/Bakcell/` qovluğuna yazılır.

## Gündəlik yeniləmə

Workflow avtomatik işləyir: hər saat `premium`, gündə 3 dəfə `sade` (`min_price=3`). Eyni növlü başqa run işləyirsə, yeni avtomatik run keçilir (premium run adi run-ı gözləmir).

- **Premium:** hər dəfə tam yenidən çəkilir (bir neçə dəqiqə).
- **Sadə:** ilk dəfə tam yığılır (təxminən 30-40 saat, 6 saatlıq hissələrlə avtomatik davam edir). Sonra hər gün **artımlı** işləyir: `Bakcell/data/sade_index.json.gz` hər prefiksin nömrə sayını saxlayır, yalnız sayı dəyişən hissələr yenidən çəkilir. Satılan nömrə siyahıdan silinir, yeni nömrə əlavə olunur.
- İlk 4 səviyyə (prefiks) hər dəfə yoxlanır (satış və yeni nömrə bir-birini ləğv edə bilər). Qaçan hallar üçün hər run bütün nömrə sahəsinin 1/42 hissəsini say dəyişməsə də tam yenidən oxuyur (hər 8 saatlıq pəncərədə başqa hissə), beləliklə hər şey təxminən 14 gündə tam yoxlanır. Üstəlik 28 gündən bir avtomatik tam yoxlama qalır. İstəsən Actions-da `full=true` seç.
- Sayt dəqiqədə təxminən 9 sorğudan çox buraxmır (bir neçə runner da kömək etmir), ona görə tam yoxlama uzun çəkir.

## Nəticə formatı

Fayllarda **yalnız nömrə** var (`055 335 24 50`), qiymət fayl adındadır:

- `DB/Bakcell/Platinum_1800.json`, `Gold_400.json`, `Titanium_750.json`, `Silver_125.json`, `Silver_300.json`, `Bronze_50.json`, `Bronze_200.json`, `Chrome_100.json`, `Iron_50.json` (ad = kateqoriya, rəqəm = ₼)
- `DB/Bakcell/Simple_3/055_00.json` … `099_99.json` — Sadə nömrələr, qovluq adında dəqiq qiymət (`Simple_<qiymət>`), fayl adı = operator prefiksi və nömrənin ilk iki rəqəmi (təxminən 0.5 MB hər fayl)
- `DB/Bakcell/Dublikat.json` — iki kateqoriyada çıxan nömrələr: `number`, `kept`, `price`, `also`, `diff`

Qaydalar:
- Hər run saytda olmayan nömrələri silir (satılmış sayılır).
- Eyni nömrə iki kateqoriyada çıxsa, **ən ucuz** qiymətli qalır.
- Saytın adi səhifələməsi sabit deyil (nömrələrin təxminən 30%-i buraxılır), ona görə skript `number` axtarış şablonunu (`3******`, `33*****` ...) hissələrə bölür. Hər hissədə ≤ 50 nömrə olanda bir səhifə onu tam əhatə edir. Log sonunda `toplanan` ilə `saytda` saylarının uyğunluğu yoxlanır.
- API səhifəsi alınmasa və ya siyahı şübhəli dərəcədə (50%+) azalsa, run xəta ilə dayanır və heç nə silinmir.

## ProTechtor işləri (`pt-*.yml`)

Saytın avtomatik işləri (yayım, ehtiyat nüsxə, xatırlatma, IndexNow) burada işləyir; kod `Eminlist/protector` reposunda qalır və `SITE_TOKEN` ilə oxunur. Bu işlərin jurnalına şəxsi məlumat, baza linki və ya cədvəl adları yazılmamalıdır — jurnal hamıya açıqdır.

- Açarlar (Settings → Secrets and variables → Actions → Secrets): `SITE_TOKEN` (yalnız protector, Contents: Read), `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `GH_TOKEN`, `PUSH_KEY`, `FIREBASE_SA`, `SMTP_PASS`, `TG_TOKEN`, `TG_CHAT`, `UPTIME_UA`.
- Vaxtla işləyənlər yalnız **Variables** bölməsində `SITE_JOBS` = `on` olanda başlayır. Onu yandıranda protector-dakı eyni işlər söndürülməlidir.
