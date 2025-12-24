@echo off
echo ========================================
echo   EuroXMR Bot - Docker Deployment
echo ========================================

:: Create data directory if not exists
if not exist "C:\discord-bots\euroxmr" (
    echo Creating data directory...
    mkdir "C:\discord-bots\euroxmr"
)

:: Check if .env exists
if not exist "C:\discord-bots\euroxmr\.env" (
    echo.
    echo [WARNING] .env file not found!
    echo Creating template at C:\discord-bots\euroxmr\.env
    echo.
    echo # EuroXMR Bot Configuration > "C:\discord-bots\euroxmr\.env"
    echo DISCORD_BOT_TOKEN=your_token_here >> "C:\discord-bots\euroxmr\.env"
    echo EUROXMR_API_URL=https://euroxmr.eu >> "C:\discord-bots\euroxmr\.env"
    echo.
    echo Please edit C:\discord-bots\euroxmr\.env with your bot token!
    pause
    exit /b 1
)

echo.
echo Building Docker image...
docker-compose build

echo.
echo Starting bot...
docker-compose up -d

echo.
echo ========================================
echo   Bot is running!
echo ========================================
echo.
echo Commands:
echo   docker-compose logs -f     View logs
echo   docker-compose stop        Stop bot
echo   docker-compose restart     Restart bot
echo.
echo Data stored in: C:\discord-bots\euroxmr\
echo.
pause
