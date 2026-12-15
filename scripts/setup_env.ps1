# 一句话在全新 Windows 电脑上补齐项目依赖并自检。
#
# 用法（PowerShell，项目根目录）：
#   .\scripts\setup_env.ps1
#   .\scripts\setup_env.ps1 -SkipBrowser
#   .\scripts\setup_env.ps1 -Recreate
#   .\scripts\setup_env.ps1 -IndexUrl https://pypi.tuna.tsinghua.edu.cn/simple
#
# 逻辑：按 py -3.14 → py -3.12 → py -3.11 → python 的顺序找一个 Python 3.11+，
# 然后交给 setup_env.py 完成 venv 创建、依赖安装、浏览器安装与环境自检。

$ErrorActionPreference = 'Stop'
$OutputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()

$script = Join-Path $PSScriptRoot 'setup_env.py'
if (-not (Test-Path $script)) {
    Write-Error "未找到 $script"
}

$launcher = $null
$prefix = @()

foreach ($candidate in @(@('py', @('-3.14')), @('py', @('-3.12')), @('py', @('-3.11')))) {
    $exe = $candidate[0]
    $argsPrefix = $candidate[1]
    if (Get-Command $exe -ErrorAction SilentlyContinue) {
        & $exe @argsPrefix --version 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) {
            $launcher = $exe
            $prefix = $argsPrefix
            break
        }
    }
}

if ($null -eq $launcher) {
    if (Get-Command python -ErrorAction SilentlyContinue) {
        $launcher = 'python'
        $prefix = @()
    }
}

if ($null -eq $launcher) {
    Write-Error "未找到 Python。请先安装 Python 3.11+（推荐 3.14）并安装 'py' 启动器，然后重试。"
}

$versionText = (& $launcher @prefix -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>&1)
$version = [version]($versionText -split '\r?\n')[0]
if ($version -lt [version]'3.11') {
    Write-Error "当前 Python $version 过低，要求 >= 3.11。请升级后重试。"
}

Write-Host "使用解释器：$launcher $($prefix -join ' ')（Python $version）"
& $launcher @prefix $script @args
exit $LASTEXITCODE
