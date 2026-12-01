# Một lệnh kiểm: pytest tầng 1 (LT giả) -> tự mở một AutoCAD LT -> pytest tầng 2 trong LT đó -> tắt LT.
# Phải đóng mọi AutoCAD LT trước: tầng 2 xoá sạch bản vẽ của LT nó chạy. Chi tiết: docs/testing.md
param(
  [string]$Exe = "C:\Program Files\Autodesk\AutoCAD LT 2027\acadlt.exe",
  [int]$ReadySeconds = 120
)
$ErrorActionPreference = "Continue"  # Stop + stderr của lệnh ngoài bị chuyển hướng = dừng script (PS 5.1)
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$mcp = Join-Path $root "mcp"
$ctl = Join-Path $mcp "lt_ctl.py"

Write-Host "== 1/2 pytest tầng 1 (LT giả)"
uv run --directory $mcp pytest -q
if ($LASTEXITCODE) { exit 1 }

if (Get-Process acadlt -ErrorAction SilentlyContinue) {
  Write-Host "Đóng mọi AutoCAD LT trước khi chạy check (tầng 2 xoá sạch bản vẽ của LT nó chạy)"
  exit 2
}

Write-Host "== 2/2 pytest tầng 2 trong AutoCAD LT thật"
$lt = Start-Process -FilePath $Exe -ArgumentList "/nologo", "/t", "acadltiso.dwt" -PassThru -ErrorAction Stop
try {
  uv run --directory $mcp python $ctl ready $lt.Id $ReadySeconds
  if ($LASTEXITCODE) { exit 1 }
  $env:CC_TEST_PID = $lt.Id
  uv run --directory $mcp pytest -q -m lt
  $code = $LASTEXITCODE
}
catch { Write-Host $_; $code = 1 }
finally {
  Remove-Item Env:CC_TEST_PID -ErrorAction SilentlyContinue
  if (-not $lt.HasExited) {
    uv run --directory $mcp python $ctl quit $lt.Id
    if (-not $lt.WaitForExit(30000)) {
      Write-Host "QUIT không tắt LT sau 30 s, buộc tắt"
      Stop-Process -Id $lt.Id -Force
    }
  }
}
exit $code
