@echo off
rem Initialize a git repository for the NILM dashboard project

rem Ensure you have git installed and are logged in to GitHub (or another remote)

rem Initialize repository
git init

rem Add all project files
git add .

rem First commit
git commit -m "Initial commit – NILM dashboard with mint‑green UI"

rem Create a new repository on GitHub manually (or via gh CLI) and copy its URL.
rem Example (replace <USERNAME> and <REPO_NAME> with your values):
rem git remote add origin https://github.com/<USERNAME>/<REPO_NAME>.git

rem Push to GitHub (you may be asked for credentials)
rem git branch -M main
rem git push -u origin main

rem Done
 echo "Repository initialized. Add the remote URL and push as shown above."
