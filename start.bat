@echo off
setlocal
cd /d "%~dp0"

rem Zapusk bota odnim dvoynym shchelchkom. Zapusk: start.bat
rem Sborka s nulya bez kesha:                     start.bat fresh

set "BUILD_FLAGS=--progress=plain"
if /i "%~1"=="fresh" set "BUILD_FLAGS=--no-cache --progress=plain"

echo.
echo [1/6] Checking Docker...
docker --version >nul 2>&1
if errorlevel 1 goto :no_docker
docker info >nul 2>&1
if errorlevel 1 goto :docker_off

echo [2/6] Checking .env ...
if not exist ".env" goto :make_env
goto :check_env

:make_env
copy ".env.example" ".env" >nul
echo Created .env from .env.example.
echo Notepad will open now. Replace the BOT_TOKEN placeholder with your real token from BotFather, SAVE, then close Notepad.
start /wait notepad ".env"

:check_env
findstr /c:"PASTE_YOUR_BOT_TOKEN_HERE" ".env" >nul 2>&1
if not errorlevel 1 goto :token_missing
findstr /c:"SUPERADMIN_TELEGRAM_IDS=111111111" ".env" >nul 2>&1
if not errorlevel 1 echo WARNING: SUPERADMIN_TELEGRAM_IDS is still the placeholder. The bot will start, but /grant_subscription will not work until you put your numeric Telegram ID there.

echo [3/6] Creating folders...
if not exist "storage" mkdir "storage"
if not exist "models" mkdir "models"
if not exist "insightface_models" mkdir "insightface_models"

echo [4/6] Building the image. The first build takes 10-20 minutes - this is normal while lines keep appearing.
docker compose build %BUILD_FLAGS% bot
if errorlevel 1 goto :build_failed

echo [5/6] Starting database, applying migrations, starting bot...
docker compose up -d db redis
if errorlevel 1 goto :step_failed
docker compose run --rm bot alembic upgrade head
if errorlevel 1 goto :step_failed
docker compose up -d bot celery
if errorlevel 1 goto :step_failed

echo [6/6] Waiting 15 seconds, then showing the bot log...
timeout /t 15 /nobreak >nul
docker compose ps
echo.
docker compose logs --tail=40 bot
echo.
echo FINISHED. If the log above has no ERROR or Traceback, the bot is running.
echo Next: add the bot to a Telegram test group as an administrator.
pause
exit /b 0

:no_docker
echo ERROR: Docker was not found. Install Docker Desktop, start it, then run start.bat again.
goto :fail

:docker_off
echo ERROR: Docker is installed but not running. Open Docker Desktop, wait until it is ready, then run start.bat again.
goto :fail

:token_missing
echo ERROR: BOT_TOKEN in .env is still the placeholder. Open .env, put the real token, SAVE, then run start.bat again.
goto :fail

:build_failed
echo ERROR: the image build failed. Scroll up, copy the last 80 lines of this window and send them to Claude. Do not include your token.
goto :fail

:step_failed
echo ERROR: a step failed, see the message above. Copy the last 80 lines and send them to Claude.
goto :fail

:fail
echo.
pause
exit /b 1
