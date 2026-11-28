# Forge geliştirme becerileri (Claude Code Skills)

Bu dosya yalnız **liste ve kurulum talimatıdır**. Beceriler Forge deposuna
eklenmez (kullanıcı kararı, 2026-11-29); her bulut oturumunda geçici olarak
`~/.claude/skills/` altına kurulur ve konteyner kapanınca silinir.
Kurulumdan önce her paketin `SKILL.md` dosyaları, betikleri, lisansı ve
kancaları okundu; aşağıdaki commit'ler incelenen sürümlerdir. Başka bir
commit kurulacaksa önce yeniden incelenmelidir.

## Kurulu (geçici ortam)

| Beceri | Kaynak ve commit | Lisans | Neden |
| --- | --- | --- | --- |
| `systematic-debugging` (+ `root-cause-tracing.md`, `defense-in-depth.md`, `condition-based-waiting.md`, `find-polluter.sh`) | [obra/superpowers](https://github.com/obra/superpowers) `22f0b46` | MIT | KÖK NEDEN: düzeltmeden önce kök neden, tek hipotez, 3 başarısız düzeltmeden sonra mimariyi sorgula |
| `verification-before-completion` | obra/superpowers `22f0b46` | MIT | Kanıtsız "tamamlandı" yok; komut çalıştırılmadan başarı iddiası yok |
| `test-driven-development` (+ `writing-good-tests.md`) | obra/superpowers `22f0b46` | MIT | Önce başarısız test; testin hangi bozulmayı yakaladığı adıyla yazılır; mock değil gerçek davranış |
| `receiving-code-review` | obra/superpowers `22f0b46` | MIT | İnceleme önerilerini kod tabanına göre doğrulayıp uygulamak |
| `replica-recon`, `replica-architect`, `replica-design`, `replica-build`, `replica-backend`, `replica-test`, `replica-diff`, `replica-entrepreneur`, `replica-brand`, `replica-launch`, `replica-deploy` | [Jakeschincariol/replica-skill](https://github.com/Jakeschincariol/replica-skill) `77c9436` | MIT | Referans karşılaştırma (`replica-diff/imgdiff.py`, `parity.py`), test planı ve hata kaydı biçimi |

Doğrulama (2026-11-29): Superpowers kendi testleri `skill-layout`, `skill-size`,
`systematic-debugging/test-find-polluter.sh` geçti; Replica 57/57 test geçti.
Becerilerin hiçbiri ağ, gizli anahtar veya kanca kullanmıyor (Superpowers'ın
kendi kancası kurulmadı, aşağıya bakın).

## Kurulum (yeni bulut oturumu)

```bash
S=/tmp/forge-skills && mkdir -p "$S" ~/.claude/skills && cd "$S"
git clone -q https://github.com/obra/superpowers.git && git -C superpowers checkout -q 22f0b46
git clone -q https://github.com/Jakeschincariol/replica-skill.git && git -C replica-skill checkout -q 77c9436
for s in systematic-debugging verification-before-completion test-driven-development receiving-code-review; do
  cp -r "superpowers/skills/$s" ~/.claude/skills/
done
rm -f ~/.claude/skills/systematic-debugging/condition-based-waiting-example.ts   # incelenmedi, gerekmiyor
cp -r replica-skill/replica-* ~/.claude/skills/
bash superpowers/tests/skill-layout/test-no-dev-files-in-skills.sh
bash superpowers/tests/skill-size/test-skill-size.sh
(cd replica-skill && python3 -m unittest discover -s tests)
```

Kendi bilgisayarında kalıcı kurulum isteyen için (kullanıcının kararı):
`/plugin marketplace add Jakeschincariol/replica-skill` ve
`/plugin install replica-skill@replica-skill`. Superpowers için eklenti
yerine yukarıdaki kopyalama önerilir (kanca nedeni aşağıda).

## İncelendi, kurulmadı

| Kaynak (commit, lisans) | Karar | Gerekçe |
| --- | --- | --- |
| obra/superpowers kancası `hooks/hooks.json` | Kurulmadı | Her oturum başında, temizlemede ve sıkıştırmada `using-superpowers` talimatını enjekte ediyor: sürekli token maliyeti ve davranış değişikliği. Gerekli dört beceri kancasız çalışıyor. Alt ajan dağıtan beceriler (`subagent-driven-development`, `dispatching-parallel-agents`, `requesting-code-review`) maliyet kuralları nedeniyle kurulmadı. |
| [microsoft/playwright-cli](https://github.com/microsoft/playwright-cli) `dc5f4d5`, Apache-2.0 | Kurulmadı | Kendi Playwright paketini ve ayrı tarayıcı indirmesini istiyor; ortamda Node Playwright 1.63 ve Chromium hazır ve Forge testleri (`kaggle_editor_qa.mjs`, `device_page_qa.mjs`, `connected_qa.mjs`) bunları kullanıyor. |
| [anthropics/skills](https://github.com/anthropics/skills) `e4bb5d9` | Kurulmadı | `pdf`, `docx`, `pptx`, `xlsx`, `skill-creator`, `claude-api` ortamda zaten var. `webapp-testing` (Apache-2.0) Python Playwright istiyor (kurulu değil); Node Playwright testlerimizin aynısı. |
| [Autodesk/claude-browser-test-skills](https://github.com/Autodesk/claude-browser-test-skills) `f11f48f`, Apache-2.0 | Kurulmadı | Markdown test senaryosundan `.spec.ts` derleyen dört aşamalı akış (`compiler` tek başına 55 KB talimat); Forge testleri zaten derlenmiş Playwright betikleri. |
| [czlonkowski/blender-web-3d-skill](https://github.com/czlonkowski/blender-web-3d-skill) `858762f`, MIT | Ertelendi | Blender 4.x/5.x gerektiriyor (kurulu değil). İçeriğin çoğu web sunumu (AgX, shader, bloom, Vercel). F01 mobil yolu OpenMesh kapısıyla doğrulandı; meshopt/KTX2 ihtiyacı doğarsa (F01.09 telefon ölçümü) veya F05 UV/malzeme aşamasında kurulacak. |
| [colinurbs/claude-modeling-skills](https://github.com/colinurbs/claude-modeling-skills) `cbdac4f`, MIT | Ertelendi | Blender ile elle oyun varlığı modelleme ve mocap yeniden hedefleme. Elle modelleme Forge'un "görselden gerçek AI üretimi, kalıp yok" ilkesinin dışında; `game-animation` (yeniden hedefleme, döngü, ayak kayması) F06/F07 iskelet ve animasyon aşamasında değerlendirilecek. |

## Kullanım kuralları

- Beceriler AGENTS.md ve ana listenin aşama sırasını değiştirmez; F01 bitmeden F02'ye geçilmez.
- Replica becerileri Forge'da yalnız referans karşılaştırma ve test/hata kaydı için kullanılır; uygulama kopyalama akışı (brand, launch, deploy) Forge kapsamı dışındadır.
- Ücretli hizmet açılmaz, gizli anahtar paylaşılmaz.
