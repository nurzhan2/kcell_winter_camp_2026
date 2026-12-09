# Слияние веток агентов в main по порядку зависимостей + тесты.
# Запускать в C:\dev\kcell-case сколько угодно раз (агенты продолжают работать).
Set-Location C:\dev\kcell-case
$py = ".\.venv\Scripts\python"
foreach ($b in "core", "api", "library", "editor", "mobile") {
    git merge --no-edit "agent/$b" 2>&1 | Select-Object -Last 1
    if ($LASTEXITCODE -ne 0) {
        Write-Host ("КОНФЛИКТ в agent/" + $b + " - реши в main (claude поможет), затем git commit") -ForegroundColor Red
        exit 1
    }
}
& $py manage.py migrate -v0
& $py manage.py test 2>&1 | Select-Object -Last 4
# раздать свежий main агентам: в окне агента сказать "сделай git merge main"
