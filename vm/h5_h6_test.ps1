# H5/H6 testleri: E7 kopya sayisi deneyi, arac karsilastirmasi (aeskeyfind / findaes / McLaren vd. 2019),
# etiketsiz bulgularin capraz kontrolu, tarama hizi (1/4/16 GB) ve grafikler.
# E7 her calistirmada yeniden yapilmaz: sonuc varsa atlanir (-E7Yeniden ile zorla).
# Kullanim (E:\cryptostack icinde):
#   powershell -ExecutionPolicy Bypass -File vm\h5_h6_test.ps1 -Limit 1      (once kisa deneme, ~20-30 dk)
#   powershell -ExecutionPolicy Bypass -File vm\h5_h6_test.ps1               (tamami, gece)
#   powershell -ExecutionPolicy Bypass -File vm\h5_h6_test.ps1 -Esik         (Asama 1 esik taramasi da, +1-2 saat)
# Yarida kalirsa ayni komut kaldigi yerden surer (dokum basina sonuclar saklanir).
# Final test (evaluate_test.py) TEKRAR CALISTIRILMAZ: CryptoStack sonuclari test_sonuclari\*.json'dan okunur.
param(
  [string]$Data = "E:\cs-data",
  [string]$Py = "E:\Tools\Python314\python.exe",
  [int]$Workers = 3,
  [int]$Limit = 0,
  [string]$Sizes = "1,4,16",
  [switch]$Esik,
  [switch]$NoE7,
  [switch]$E7Yeniden
)
$ErrorActionPreference = "Continue"
$env:PYTHONUTF8 = "1"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Set-Location (Split-Path $PSScriptRoot -Parent)
Start-Transcript -Append (Join-Path $Data "h5-h6-log.txt") | Out-Null
$t0 = Get-Date
function Step([string]$m) { Write-Host "===== $(Get-Date -Format HH:mm) $m =====" -ForegroundColor Cyan }

& $Py -c "import matplotlib, pytest" 2>$null
if ($LASTEXITCODE -ne 0) { Step "matplotlib / pytest kuruluyor"; & $Py -m pip install matplotlib pytest | Out-Host }

Step "birim testleri (yeniden uygulamalar dahil)"
& $Py -m pytest -q tests | Out-Host

$e7json = Join-Path $Data "model\e7\e7_sonuclar.json"
if ((Test-Path $e7json) -and -not $E7Yeniden) { Write-Host "E7 sonucu var, atlaniyor: $e7json" }
elseif (-not $NoE7) {
  Step "E7: ChaCha20 kopya sayisi deneyi (1, 2, 4, 8 kopya; ~5-10 dk)"
  & $Py experiments\e7_kopya_sayisi.py --n 300 --workers $Workers --out (Join-Path $Data "model\e7") | Out-Host
}

$lim = @(); if ($Limit -gt 0) { $lim = @("--limit", "$Limit") }
Step "H6 + H5: arac karsilastirmasi ve etiketsiz bulgu capraz kontrolu"
& $Py scripts\karsilastirma.py --data $Data --workers $Workers @lim | Out-Host

$hs = $Sizes; if ($Limit -gt 0) { $hs = "1" }
$sw = @("--no-sweep"); if ($Esik) { $sw = @("--sweep-dumps", "3") }
Step "Tarama hizi: $hs GB"
& $Py scripts\hiz_olcumu.py --data $Data --sizes $hs @sw | Out-Host

Step "Grafikler"
& $Py scripts\grafikler.py --data $Data --e7 (Join-Path $Data "model\e7\e7_sonuclar.json") | Out-Host

$dk = [Math]::Round(((Get-Date) - $t0).TotalMinutes)
Write-Host "BITTI $(Get-Date -Format HH:mm) ($dk dk). Yapistirilacak dosyalar:" -ForegroundColor Green
Write-Host "  $Data\model\karsilastirma\karsilastirma_raporu.md"
Write-Host "  $Data\model\hiz\hiz_raporu.md"
Write-Host "  $Data\model\e7\e7_tablo.md"
Write-Host "  Grafikler: $Data\model\grafikler\"
Stop-Transcript | Out-Null
