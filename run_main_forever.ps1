# Запускает main.py бесконечно: ждёт завершения, затем пауза 60 сек и снова

param(
    [string]$Query,
    [string]$XPath,
    [string]$Out,
    [ValidateSet('DEBUG','INFO','WARNING','ERROR')]
    [string]$LogLevel,
    [switch]$Trace,
    [string]$TraceOut,
    [switch]$Once
)

$scriptDir = Split-Path -Parent $PSCommandPath
Set-Location -Path $scriptDir

# Определяем команду Python
$pythonCmd = $null
if (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonCmd = 'python'
}
elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $pythonCmd = 'py'
}
else {
    Write-Error "Python не найден в PATH. Установите Python или добавьте его в PATH."
    exit 1
}

$mainPath = Join-Path $scriptDir 'main.py'

# Build args to pass into main.py
$pyArgs = @()
if ($Query)    { $pyArgs += @('--query', $Query) }
if ($XPath)    { $pyArgs += @('--xpath', $XPath) }
if ($Out)      { $pyArgs += @('--out', $Out) }
if ($LogLevel) { $pyArgs += @('--log-level', $LogLevel) }
if ($Trace)    { $pyArgs += '--trace' }
if ($TraceOut) { $pyArgs += @('--trace-out', $TraceOut) }

# Also forward any raw/unrecognized args to Python (supports passing --flags directly)
if ($args.Count -gt 0) { $pyArgs += $args }


while ($true) {
    $start = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Write-Host "[$start] Запуск main.py..."
    & $pythonCmd $mainPath @pyArgs
    $exitCode = $LASTEXITCODE
    $end = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Write-Host "[$end] main.py завершился с кодом $exitCode. Ожидание 60 секунд..."
    if ($Once) { break }
    Start-Sleep -Seconds 60
}
