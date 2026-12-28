# ClipHunter · rychlý start

Rozbal celý ZIP a otevři složku ClipHunter. Aplikace běží na tvém počítači. Žádný účet, cloud ani API klíč nepotřebuješ. Při prvním spuštění si vyzkoušej video Neon Drive.

## Linux

1. Ve složce ClipHunter otevři terminál. V KDE Dolphin stačí stisknout F4.
2. Spusť `bash start.sh`.
3. Pokud se prohlížeč neotevře, zkopíruj do něj celou adresu z terminálu včetně náhodného konce. Terminál nech otevřený.

Potřebuješ Python 3.10 nebo novější, FFmpeg a ffprobe. Verzi ověříš příkazy `python3 --version`, `ffmpeg -version` a `ffprobe -version`. Když něco chybí, použij správce balíčků své distribuce.

- Arch Linux a EndeavourOS – `sudo pacman -S --needed python ffmpeg`
- Debian a Ubuntu – `sudo apt install python3 python3-venv ffmpeg`

## Windows

1. Nainstaluj 64bitový Python 3.12 včetně Python Launcheru a FFmpeg s ffprobe. Pokud používáš winget, můžeš v PowerShellu spustit postupně `winget install -e --id Python.Python.3.12` a `winget install -e --id Gyan.FFmpeg`.
2. Pokud máš FFmpeg stažený jako ZIP, můžeš místo úpravy PATH dát ffmpeg.exe a ffprobe.exe do podsložky `ffmpeg\bin` v projektu.
3. Dvakrát klikni na `start.bat`. Pokud se program po instalaci nenajde, otevři nový terminál nebo se odhlas a znovu přihlas.

## První klip

1. Klikni na **Vyzkoušet ukázkové video**. Dostaneš tři návrhy po sedmi sekundách. Případně vyber vlastní video. Před výběrem můžeš změnit nastavení hledání.
2. Kliknutím na návrh změníš náhled. Fajfka určuje, které klipy se mají exportovat. Křížek odstraní návrh. Tlačítko **Přidat úsek** přidá klip od aktuální pozice, pokud se do videa vejde.
3. Uprav začátek a konec v sekundách. Můžeš také kliknout do časové osy a použít tlačítka **[** a **]**. Mezerník přehrává a pozastavuje, když není aktivní formulářový prvek.
4. Pro YouTube Shorts nebo TikTok vyber **9:16**. Pokud chceš zachovat celý záběr z hry, zvol **Rozmazané pozadí**. Pro oříznutí na důležité místo zvol **Vyplnit obraz** a posuň výřez. Nastavení můžeš přenést na všechny návrhy.
5. Vlastní titulky ve formátu SRT můžeš otevřít nebo vložit do textového pole. Používej UTF-8 a časy z původního videa. Příklad je v `tools/example.srt`. Pro započítání reakcí z titulků do výběru spusť znovu **Najít klipy**. Tím se nahradí ruční úpravy návrhů.
6. Zvol **Exportovat**. Přehrávač výsledku ukáže skutečný výřez a animaci. Stáhni si MP4, samostatné SRT nebo ZIP se všemi výsledky.
7. Až budeš mít všechno uložené, ukonči aplikaci v terminálu přes **Ctrl+C**.

**Pozor na neuložené klipy.** Obnovením stránky ztratíš úpravy. Otevření nového zdroje nebo ukončení programu odstraní dočasné soubory. Původní video zůstane beze změny. Aplikaci používej v jedné kartě.

## Automatický přepis a sledování obličeje

Tyto funkce jsou volitelné. Na instalaci balíčků a první stažení každého modelu potřebuješ internet. Doporučený je Python 3.12. Používej běžnou 64bitovou verzi Pythonu.

- Linux – ukonči aplikaci, spusť `bash install-ai.sh` a potom `bash start.sh`. Pro konkrétní interpreter lze použít `PYTHON=python3.12 bash install-ai.sh`.
- Windows – ukonči aplikaci, spusť `install-ai.bat`, počkej na úspěšné dokončení a spusť `start.bat`.

V nastavení hledání vyber **Automaticky • Whisper**, jazyk mluveného slova a model. Tiny je vhodný na rychlé zkoušky. Base je výchozí. Small zabere více paměti. Po hledání se přepis objeví jako upravitelné SRT. Před exportem oprav jména a nepřesnosti. Češtinu můžeš nastavit ručně.

**Sledovat obličej** při exportu hledá největší čelně natočený obličej. Pohyb výřezu uvidíš až ve výsledku. Malá kamera v rohu, profil, více tváří nebo tma mohou způsobit chyby. Pokud žádný obličej nenajde, použije pevný výřez. Pro stabilní kameru v rohu je často lepší ruční poloha.

Na Linuxu s vývojovými soubory OpenCV, kaskádami, pkg-config a kompilátorem C++ můžeš použít i samotnou detekci bez Python balíčků. Spusť `bash tools/build-faces.sh` a restartuj ClipHunter.

## Když se něco nedaří

- Otevři program přes spouštěcí skript. Přímé otevření HTML nezapne zpracování videa.
- Chybí náhled u MKV nebo jiného kodeku? Klikni na **Vytvořit kompatibilní náhled**. Export vychází z originálu. Převod celého zdroje může chvíli trvat.
- Pro vložené titulky musí mít FFmpeg filtr ass (libass). Pro MP4 musí podporovat libx264 a AAC. Na Linuxu měj dostupné písmo s českými znaky, například Liberation Sans.
- Aplikace potřebuje místo pro místní kopii videa, náhled, klipy a jejich ZIP. Máš-li málo místa v /tmp, vyber existující složku na větším disku příkazem `bash start.sh --temp-dir "$HOME"`.
- Pokud instalace rozšíření selže, můžeš stále použít základní verzi přes `python3 cliphunter.py` nebo `py -3 cliphunter.py`. Pro rozšíření zkontroluj verzi Pythonu, přístup k internetu a podporu dané platformy.
- Pokud nejde otevřít místní port, použij dávkový režim. Složka pro výsledky ještě nesmí existovat.

```bash
python3 batch.py --quality 720 --srt tools/example.srt -o zkouska
python3 batch.py "moje-video.mp4" --count 5 --length 30 --ratio vertical --mode fit -o moje-klipy
```

Na Windows nahraď `python3` za `py -3`. Pro dávkové spuštění s rozšířeními použij `.venv/bin/python` nebo `.venv\Scripts\python.exe`.
