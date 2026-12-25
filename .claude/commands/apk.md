---
description: APK build, xəta düzəlt, ölçü yoxla
---

1. `gradle assembleGithubDebug` işə sal (repo-da gradlew yoxdur, CI Gradle 8.11.1 işlədir).
2. Xəta varsa: ən kiçik düzəlişi et, təkrar build et. Maksimum 3 cəhd.
3. Build keçdisə: APK yolunu və ölçüsünü yaz.
4. Release üçün xəbərdarlıq: signing və minify qurulub, release APK yalnız CI-də (`.github/workflows/build.yml`) yığılır, burada yığma.
