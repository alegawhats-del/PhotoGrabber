# Photo Grabber PRO

Программа для Windows: скачивает фотографии и данные автомобиля из объявлений
AutoScout24, Otomoto, Mobile.de, Autoplius и Openlane. Встроенный ИИ оставляет только фото автомобиля.

![Главное окно](docs/screenshot.png)

## Установка

Откройте [последний релиз](https://github.com/alegawhats-del/PhotoGrabber/releases/latest) и скачайте установщик:

- `PhotoGrabber-Setup-x.y.z.exe` — версия с лицензионным ключом;
- `PhotoGrabberFree-Setup-x.y.z.exe` — версия без ключа.

Программа сама проверяет обновления при запуске. Для работы нужен установленный Google Chrome.

## Выпуск новой версии

1. Поднять `VERSION` в `photo_grabber.py`.
2. Переписать `NOTES.md` — этот текст увидят пользователи в окне обновления.
3. Запушить в `main`. Конвейер соберёт оба установщика, проверит их, опубликует релиз и обновит `version.json`.
