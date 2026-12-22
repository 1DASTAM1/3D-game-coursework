# The wild West

Шутер от первого лица для **Windows 11**, выполненный в стилистике Дикого Запада. Игра реализована на C++17 с использованием **Ray Casting** и вдохновлена визуальным стилем **Doom (1993)** и **Wolfenstein 3D**. В игре есть несколько типов противников, оружие, двери и генерация уровней на основе TOAD-GAN с проверкой проходимости.

Готовая версия включает переносимые **Python и PyTorch** в `GenerationMAP/runtime`: отдельно устанавливать или скачивать их для запуска игры не требуется. Эта папка должна поставляться вместе с игрой.

## Сборка через CMake

Используется **MinGW-w64 GCC/G++ 16.2.0 из MSYS2 UCRT64**, стандарт C++17. Нужны Windows 11 x64, CMake 3.24 или новее, Ninja и Git. Добавьте каталоги этих инструментов, включая `gcc`, `g++` и `windres`, в `PATH`. Текущая конфигурация рассчитана на MinGW, сборка MSVC не поддерживается.

Выполните из папки проекта, содержащей `CMakeLists.txt`:

```powershell
cmake -S . -B build-mingw -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build-mingw --target The_wild_West --parallel 4
.\The_wild_West.exe
```

Исполняемый файл появится рядом с `CMakeLists.txt`, иконка встраивается автоматически. При первой сборке CMake скачивает SFML, nlohmann/json и недостающие компоненты генератора. Если готовая папка `GenerationMAP/runtime` уже включена в проект, Python и PyTorch повторно не скачиваются; при её отсутствии CMake подготовит их автоматически. Для первой сборки требуется интернет. Шрифт Arial копируется из установленной Windows. Для PyTorch могут потребоваться системные библиотеки Microsoft Visual C++ Redistributable x64.

## Обучение модели

Скрипт обучения `train_toad_gan.py` и три исходные карты находятся в папке `GenerationMAP/train`. Обучение выполняется отдельно от игры. При генерации уровней используются готовые веса из `GenerationMAP/checkpoints`.

Файлы обучения не входят в готовый архив `game.zip`.

## Библиотеки, авторы и лицензии

| Компонент | Назначение | Авторы / правообладатели | Лицензия |
| --- | --- | --- | --- |
| [SFML 3.0.2](https://github.com/SFML/SFML/tree/3.0.2) | Окно, ввод, звук, графика | Laurent Gomila и участники SFML | zlib/libpng |
| [nlohmann/json 3.11.3](https://github.com/nlohmann/json/tree/v3.11.3) | Чтение JSON | Niels Lohmann и участники | MIT |
| [TOAD-GAN](https://github.com/Mawiszus/TOAD-GAN) | Нейросетевая генерация карт | Maren Awiszus, Frederik Schubert, Bodo Rosenhahn | MIT; текст в `GenerationMAP/upstream/LICENSE` |

## Скачать игру

1. Откройте [страницу релиза v1.0](https://github.com/1DASTAM1/3D-game-coursework/releases/tag/v1.0).
2. В разделе **Assets** скачайте `game.zip`.
3. Распакуйте архив целиком и запустите `The_wild_West.exe`.

Сборка для Windows x64. Python и PyTorch уже включены, отдельно устанавливать их не нужно.
