# Test kumesini gece kendi kendine buyutur, sonra final testi yeni dokumlerle genisletir.
# Kullanim (E:\cryptostack icinde):
#   powershell -ExecutionPolicy Bypass -File vm\gece_test.ps1
#   powershell -ExecutionPolicy Bypass -File vm\gece_test.ps1 -Debian 35 -Fedora 15 -NoEval
# Hedefler TOPLAM test dokumu sayisidir (onceki dokumler dahil); yarida kalirsa ayni komut kaldigi yerden surer.
# - Her VM en cok -Batch dokumde bir temiz kapatilip yeniden acilir (3 dk'da kapanmazsa zorla kapatilir).
# - Bir tur hata verirse sonraki tura gecer; ust uste 3 tur yeni dokum gelmezse o VM birakilir.
param(
  [string]$Data = "E:\cs-data",
  [string]$Py = "E:\Tools\Python314\python.exe",
  [int]$Debian = 35,
  [int]$Fedora = 15,
  [int]$Batch = 10,
  [switch]$NoEval
)
$ErrorActionPreference = "Continue"
$env:Path += ";C:\Program Files\Oracle\VirtualBox"
$env:PYTHONUTF8 = "1"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Set-Location (Split-Path $PSScriptRoot -Parent)
Start-Transcript -Append (Join-Path $Data "gece-test-log.txt") | Out-Null

function Count-Test([string]$vm) {
  $n = 0
  foreach ($l in Get-Content (Join-Path $Data "runs.jsonl")) {
    if (-not $l.Trim()) { continue }
    try { $r = $l | ConvertFrom-Json } catch { continue }
    if ($r.vm -eq $vm -and $r.split -eq "test" -and $r.stored_as -and -not $r.error) { $n++ }
  }
  return $n
}

function State([string]$vm) {
  $s = VBoxManage showvminfo $vm --machinereadable 2>$null | Select-String '^VMState='
  if ($s) { return $s.ToString() } else { return "VMState=missing" }
}

function Stop-Vm([string]$vm) {
  if ((State $vm) -match 'poweroff|aborted|saved|missing') { return }
  VBoxManage controlvm $vm acpipowerbutton 2>$null | Out-Null
  $t = 0
  while ((State $vm) -notmatch 'poweroff|aborted' -and $t -lt 180) { Start-Sleep 5; $t += 5 }
  if ((State $vm) -notmatch 'poweroff|aborted') {
    Write-Host "$vm 3 dakikada kapanmadi, zorla kapatiliyor" -ForegroundColor Yellow
    VBoxManage controlvm $vm poweroff 2>$null | Out-Null
    Start-Sleep 10
  }
  Start-Sleep 15
}

function Collect([string]$vm, [int]$port, [int]$target) {
  if ($target -le 0) { return }
  if ((State $vm) -match 'missing') { Write-Host "$vm bulunamadi, atlaniyor (VBoxManage list vms)" -ForegroundColor Red; return }
  $empty = 0
  for ($i = 1; $i -le 15; $i++) {
    $n = Count-Test $vm
    Write-Host "===== $(Get-Date -Format HH:mm) $vm test dokumu: $n / $target =====" -ForegroundColor Cyan
    if ($n -ge $target) { return }
    if ($empty -ge 3) { Write-Host "DUR: $vm 3 turdur yeni dokum vermedi, VM penceresine bak" -ForegroundColor Red; return }
    Stop-Vm $vm
    VBoxManage startvm $vm --type gui | Out-Host
    try {
      & $Py vm\collect.py --vm $vm --user csc --ssh-port $port --profile luks --out $Data --no-restore `
          --sessions 1 --runs ([Math]::Min($Batch, $target - $n)) --split test | Out-Host
    } catch { Write-Host "collect hatasi: $_" -ForegroundColor Red }
    Stop-Vm $vm
    if ((Count-Test $vm) -gt $n) { $empty = 0 } else { $empty++ }
  }
}

foreach ($v in "cs-ubuntu", "cs-debian", "cs-fedora") { Stop-Vm $v }
$free = [Math]::Round((Get-PSDrive E).Free / 1GB)
Write-Host "E: bos alan $free GB (yeni test dokumu basina ~0.5 GB)" -ForegroundColor Cyan

Collect "cs-debian" 2223 $Debian
Collect "cs-fedora" 2224 $Fedora

Write-Host "Toplam test dokumu: cs-debian $(Count-Test 'cs-debian'), cs-fedora $(Count-Test 'cs-fedora')" -ForegroundColor Green
if (-not $NoEval) {
  Write-Host "===== $(Get-Date -Format HH:mm) final test genisletiliyor (yalnizca yeni dokumler taranir) =====" -ForegroundColor Cyan
  & $Py scripts\evaluate_test.py --data $Data --extend 2>&1 | Tee-Object -Append (Join-Path $Data "test-log.txt") | Out-Host
}
Write-Host "BITTI $(Get-Date -Format HH:mm). Rapor: $Data\model\test_sonuclari\test_raporu.md" -ForegroundColor Green
Stop-Transcript | Out-Null
