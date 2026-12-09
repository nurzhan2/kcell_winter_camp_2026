# Запуск параллельных агентов. Из C:\dev\kcell-case:  powershell -ExecutionPolicy Bypass -File agents\start.ps1
# Модели: core и api на opus, остальные на sonnet (меньше упираемся в лимиты).
$main = "C:\dev\kcell-case"
$agents = [ordered]@{ core = "opus"; api = "opus"; library = "sonnet"; editor = "sonnet"; mobile = "sonnet" }

Set-Location $main
git add -A; git commit -q -m "chore: agents setup" 2>$null

foreach ($name in $agents.Keys) {
    $dir = "C:\dev\kc-$name"
    if (-not (Test-Path $dir)) { git worktree add -q $dir -b "agent/$name" }
    $prompt = "Ты агент $($name.ToUpper()). Прочитай agents/$name.md и agents/CONTRACT.md и выполняй задачу до конца, коммить по шагам."
    $cmd = "claude --model $($agents[$name]) --permission-mode acceptEdits `"$prompt`""
    if (Get-Command wt -ErrorAction SilentlyContinue) {
        wt -w 0 new-tab --title $name -d $dir powershell -NoExit -Command $cmd
    } else {
        Start-Process powershell -WorkingDirectory $dir -ArgumentList "-NoExit", "-Command", $cmd
    }
}
Write-Host "Агенты запущены: $($agents.Keys -join ', '). Слияние: agents\merge.ps1"
