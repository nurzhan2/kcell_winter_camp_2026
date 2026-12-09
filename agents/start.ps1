# Запуск параллельных агентов. Из C:\dev\kcell-case:  powershell -ExecutionPolicy Bypass -File agents\start.ps1
# core и api на opus, остальные на sonnet (меньше упираемся в лимиты).
$main = "C:\dev\kcell-case"
$agents = [ordered]@{ core = "opus"; api = "opus"; library = "sonnet"; editor = "sonnet"; mobile = "sonnet" }

Set-Location $main
git add -A; git commit -q -m "chore: agents setup" 2>$null

foreach ($name in $agents.Keys) {
    $dir = "C:\dev\kc-" + $name
    if (-not (Test-Path $dir)) { git worktree add -q $dir -b ("agent/" + $name) }
    # промпт без пробелов в аргументах: агент сам читает файл задания
    $launcher = Join-Path $dir "run-agent.ps1"
    $prompt = "Прочитай agents/" + $name + ".md и agents/CONTRACT.md и выполняй задачу до конца, коммить по шагам."
    $body = "claude --model " + $agents[$name] + " --permission-mode acceptEdits '" + $prompt + "'"
    Set-Content -Path $launcher -Value $body -Encoding UTF8
    if (Get-Command wt -ErrorAction SilentlyContinue) {
        wt -w 0 new-tab --title $name -d $dir powershell -NoExit -ExecutionPolicy Bypass -File $launcher
    } else {
        Start-Process powershell -WorkingDirectory $dir -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-File", $launcher
    }
}
Write-Host ("Агенты запущены: " + ($agents.Keys -join ", ") + ". Слияние: agents\merge.ps1")
