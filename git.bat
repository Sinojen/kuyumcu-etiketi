@echo off
REM Git wrapper for this repo (works even without global safe.directory)
cd /d "%~dp0"
git -c safe.directory=E:/Cursor/usta-kuka-tesbih %*
