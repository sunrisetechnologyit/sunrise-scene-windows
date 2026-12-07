# azioni.ps1 - generic desktop actions, run by demo.ps1 when AZIONI (base64 JSON) is set.
# JSON: [{"scena": 3, "passi": [[{"a": "apri blocco note", "v": ""}], [{"a": "scrivi", "v": "Hello"}]]}]
# Uses the functions and variables already defined by demo.ps1 (dot-sourced).

function ClassePrima($classe) { (Radice).FindFirst([Windows.Automation.TreeScope]::Children, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, $classe))) }
function Tasti($s) { [Windows.Forms.SendKeys]::SendWait($s) }
function Sistema($w, $larg = 0.62, $alt = 0.70) {
  [Mx]::SetWindowPos([IntPtr]$w.Current.NativeWindowHandle, [IntPtr]::Zero, [int]($SW * 0.12), [int]($SH * 0.10), [int]($SW * $larg), [int]($SH * $alt), 0x44) | Out-Null; Start-Sleep 1.0
}
function Attiva { if (-not $script:finestraAttiva) { throw "no active window" }; return $script:finestraAttiva }
# rectangles of what MUST be visible: post.py frames them and reports the steps it could not check
function Bersaglio($r) { if ($r.Width -gt 0 -and $r.Width -lt $SW * 0.9 -and $r.Height -gt 0 -and $r.Height -lt $SH * 0.9) { Ev "ber_a" $r.X $r.Y 0; Ev "ber_b" ($r.X + $r.Width) ($r.Y + $r.Height) 0 } }
function BersaglioXY($x, $y, $w, $h) { Ev "ber_a" $x $y 0; Ev "ber_b" ($x + $w) ($y + $h) 0 }
function TestoDi($w) {
  foreach ($tipo in @([Windows.Automation.ControlType]::Document, [Windows.Automation.ControlType]::Edit)) {
    $d = $w.FindFirst([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ControlTypeProperty, $tipo)))
    if (-not $d) { continue }
    try { return $d.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value } catch {}
    try { return $d.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern).DocumentRange.GetText(-1) } catch {}
  }
  return $null
}
function DeveEsistere($nome) {
  if ($nome -match '[\\/:]') { return }
  if (-not (Get-ChildItem (Join-Path $env:USERPROFILE "Documents") -Filter "$nome*" -ErrorAction SilentlyContinue)) { throw "result not verified: '$nome' is not in Documents" }
}
function ZoomFinestra { $w = Attiva; ZoomEl $w.Current.BoundingRectangle 1.12 }
# context menu may open upwards or downwards: frame it around the "New" row, with room for the submenu on the right
function ZoomMenu($voce) { $r = $voce.Current.BoundingRectangle; Zoom ($r.X + $r.Width) ($r.Y + $r.Height / 2) (1100 * $k); $menu = [Windows.Automation.TreeWalker]::ControlViewWalker.GetParent($voce); if ($menu) { Bersaglio $menu.Current.BoundingRectangle } else { Bersaglio $r } }
# frame the Name column of File Explorer (right of the navigation pane, first rows), where the new name is typed
function ZoomScrittura { $r = (Attiva).Current.BoundingRectangle; Muovi ([int]($r.X + 560 * $k)) ([int]($r.Y + 340 * $k)) 500; Zoom ($r.X + 430 * $k) ($r.Y + 260 * $k) (860 * $k); Start-Sleep 0.6; $casella = [Windows.Automation.AutomationElement]::FocusedElement.Current.BoundingRectangle; if ($casella.Height -lt 70 * $k) { Bersaglio $casella } }
function Trova($nome, $secondi = 6) {
  $e = $null
  if ($script:finestraAttiva) { $e = Cerca $script:finestraAttiva @($nome) 2 }
  if (-not $e) { $e = Cerca (Radice) @($nome) $secondi }
  if (-not $e) { throw "element '$nome' not found" }
  return $e
}
function Bottone([string[]]$nomi) { $w = Attiva; $b = Cerca $w $nomi 4; if (-not $b) { $b = CercaId $w $nomi[0] }; if (-not $b) { throw "button '$($nomi[0])' not found" }; $r = $b.Current.BoundingRectangle; Zoom ($r.X + $r.Width / 2 - 40 * $k) ($r.Y + 90 * $k) (820 * $k); Bersaglio $r; VaiEClicca $b }
function CombinazioneTasti($v) {
  $volte = 1
  if ($v -match '^(.*?)\s*x\s*(\d+)$') { $v = $Matches[1]; $volte = [int]$Matches[2] }
  $mappa = @{ enter = "{ENTER}"; backspace = "{BACKSPACE}"; delete = "{DELETE}"; canc = "{DELETE}"; invio = "{ENTER}"; tab = "{TAB}"; escape = "{ESC}"; esc = "{ESC}"; home = "{HOME}"; end = "{END}"; up = "{UP}"; down = "{DOWN}"; left = "{LEFT}"; right = "{RIGHT}"; f2 = "{F2}"; f5 = "{F5}" }
  $pref = ""; $parti = $v -split '\+'
  for ($i = 0; $i -lt $parti.Count - 1; $i++) { switch ($parti[$i].Trim().ToLower()) { "ctrl" { $pref += "^" } "shift" { $pref += "+" } "alt" { $pref += "%" } default { throw "unknown modifier $($parti[$i])" } } }
  $ultimo = $parti[$parti.Count - 1].Trim(); $t = $mappa[$ultimo.ToLower()]
  if (-not $t) { if ($ultimo.Length -ne 1) { throw "unknown key $ultimo" }; $t = $ultimo.ToLower() }
  for ($i = 0; $i -lt $volte; $i++) { Tasti ($pref + $t); Start-Sleep -m 450 }
}
function Azione($a, $v) {
  switch ($a) {
    "apri esplora file" { $w = ApriEsplora; if (-not $w) { throw "File Explorer did not open" }; Sistema $w 0.74 0.72; $script:finestraAttiva = $w; ZoomFinestra; Start-Sleep 0.8 }
    "apri blocco note" {
      Start-Process notepad.exe; Start-Sleep 3
      $w = ClassePrima "Notepad"; if (-not $w) { throw "Notepad did not open" }
      Sistema $w 0.56 0.66; $script:finestraAttiva = $w; ZoomFinestra; $r = $w.Current.BoundingRectangle; Muovi ([int]($r.X + $r.Width * 0.4)) ([int]($r.Y + $r.Height * 0.4)) 800; ClicS
    }
    "nuova cartella" {
      $w = Attiva; $r = $w.Current.BoundingRectangle; $px = [int]($r.X + $r.Width * 0.6); $py = [int]($r.Y + $r.Height * 0.6)
      Zoom $px $py (1100 * $k); Muovi $px $py 900; ClicD
      Start-Sleep 0.6; $voceNew = Trova "New" 5; ZoomMenu $voceNew; VaiEClicca $voceNew; Start-Sleep 0.6; $f = Trova "Folder" 5; Bersaglio $f.Current.BoundingRectangle; $c = Centro $f; Muovi $c[0] $c[1] 600; ClicS; Start-Sleep 0.8
      ZoomScrittura; Scrivi $v; Start-Sleep 0.6; Tasti "{ENTER}"; Start-Sleep 1.0; DeveEsistere $v
    }
    "rinomina" {
      $vecchio, $nuovo = ($v -split '>', 2) | ForEach-Object { $_.Trim() }
      if (-not $nuovo) { throw "rename needs 'Old > New'" }
      $e = Trova $vecchio; $r = $e.Current.BoundingRectangle; Zoom ($r.X + 380 * $k) ($r.Y + 190 * $k) (900 * $k); Bersaglio $r
      VaiEClicca $e; Start-Sleep 0.4; Tasti "{F2}"; Start-Sleep 0.6; Tasti "^a"; Scrivi $nuovo; Tasti "{ENTER}"; Start-Sleep 1.0; DeveEsistere $nuovo
    }
    "scrivi" {
      # typed text must be readable in the small window of the course video: zoom on the top-left text area of Notepad
      if ($script:finestraAttiva -and $script:finestraAttiva.Current.ClassName -eq "Notepad") { $r = $script:finestraAttiva.Current.BoundingRectangle; Zoom ($r.X + 330 * $k) ($r.Y + 200 * $k) (700 * $k); BersaglioXY ($r.X + 8 * $k) ($r.Y + 50 * $k) (420 * $k) (110 * $k); Start-Sleep 0.5 }
      Scrivi $v; Start-Sleep 0.8
      if ($script:finestraAttiva -and $script:finestraAttiva.Current.ClassName -eq "Notepad") { $t = TestoDi $script:finestraAttiva; if ($null -ne $t -and -not $t.Contains($v)) { throw "result not verified: the typed text is not in Notepad" } }
    }
    "tasto" { CombinazioneTasti $v; Start-Sleep 0.5 }
    "copia" { Tasti "^c"; Start-Sleep 0.6 }
    "incolla" { Tasti "^v"; Start-Sleep 0.9 }
    "menu" { ZoomFinestra; foreach ($voce in ($v -split '>')) { $m = Trova $voce.Trim() 5; Bersaglio $m.Current.BoundingRectangle; VaiEClicca $m; Start-Sleep 1.4 } }
    "clic" { $e = Trova $v; ZoomEl $e.Current.BoundingRectangle 6; Bersaglio $e.Current.BoundingRectangle; VaiEClicca $e; Start-Sleep 1.2 }
    "clic destro" {
      if ($v -in @("empty", "vuoto")) { $w = Attiva; $r = $w.Current.BoundingRectangle; $px = [int]($r.X + $r.Width * 0.6); $py = [int]($r.Y + $r.Height * 0.6); Zoom $px $py (1100 * $k); Muovi $px $py 900; ClicD; Start-Sleep 0.6; $voceNew = Cerca (Radice) @("New") 3; if ($voceNew) { ZoomMenu $voceNew } }
      else { $e = Trova $v; $r = $e.Current.BoundingRectangle; Zoom ($r.X + 380 * $k) ($r.Y + 190 * $k) (900 * $k); Bersaglio $r; VaiEClicca $e $true }
      Start-Sleep 1.2
    }
    "doppio clic" { $e = Trova $v; ZoomEl $e.Current.BoundingRectangle 6; Bersaglio $e.Current.BoundingRectangle; $c = Centro $e; Muovi $c[0] $c[1]; Premi $false; Rilascia $false; Start-Sleep -m 110; Premi $false; Rilascia $false; Start-Sleep 1.8 }
    "salva come" {
      Tasti "^+s"; Start-Sleep 2.2
      $dlg = (Radice).FindFirst([Windows.Automation.TreeScope]::Descendants, (New-Object Windows.Automation.PropertyCondition([Windows.Automation.AutomationElement]::ClassNameProperty, "#32770")))
      if (-not $dlg) { throw "Save As dialog did not open" }
      ZoomEl $dlg.Current.BoundingRectangle 1.15; Bersaglio $dlg.Current.BoundingRectangle; Start-Sleep 0.8; Scrivi $v; Start-Sleep 0.8; Tasti "{ENTER}"; Start-Sleep 1.8; ZoomFinestra; DeveEsistere $v
    }
    "salva" { Tasti "^s"; Start-Sleep 1.5 }
    "ingrandisci" { Bottone @("Maximize", "Restore Down", "Restore"); ZoomTutto; Start-Sleep 1.6 }
    "riduci" { Bottone @("Minimize"); ZoomTutto; Start-Sleep 1.4 }
    "chiudi" { Bottone @("Close"); ZoomTutto; Start-Sleep 1.4; $script:finestraAttiva = $null }
    "sposta finestra" {
      $w = Attiva; ZoomTutto; $r = $w.Current.BoundingRectangle
      Muovi ([int]($r.X + $r.Width * 0.45)) ([int]($r.Y + 18)) 900; Premi $false; Start-Sleep -m 250
      Muovi ([int]($r.X + $r.Width * 0.45 + 280 * $k)) ([int]($r.Y + 18 + 110 * $k)) 1200; Rilascia $false; Start-Sleep 0.8
    }
    "ridimensiona finestra" {
      $w = Attiva; ZoomTutto
      foreach ($d in @(@(-300, -180), @(360, 220))) {
        $r = $w.Current.BoundingRectangle; $ax = [int]($r.X + $r.Width - 4); $ay = [int]($r.Y + $r.Height - 4)
        Muovi $ax $ay 900; Premi $false; Start-Sleep -m 250; Muovi ($ax + $d[0] * $k) ($ay + $d[1] * $k) 1300; Rilascia $false; Start-Sleep 0.9
      }
    }
    "attendi" { Start-Sleep ([Math]::Min(8.0, [double]$v)) }
    default { throw "unknown action '$a'" }
  }
}

$elenco = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($env:AZIONI)) | ConvertFrom-Json
foreach ($s in $elenco) {
  $script:finestraAttiva = $null
  try { (New-Object -ComObject Shell.Application).MinimizeAll(); Start-Sleep 1.5 } catch {}
  Ev "scena" ([int]$s.scena)
  ZoomTutto; Start-Sleep 0.6
  $n = 0
  foreach ($passo in $s.passi) {
    $n++
    Ev "passo" $n
    $verificato = $true   # only opening/waiting steps: the window check is enough, no review needed
    foreach ($az in @($passo)) {
      if ($az.a -notin @("apri blocco note", "apri esplora file", "attendi")) { $verificato = $false }
      try { ChiudiAvvisi; Azione $az.a $az.v; Log "scene $($s.scena) step $n : $($az.a) ok" }
      catch { $verificato = $false; Log "AZIONE NON RIUSCITA: scene $($s.scena) step $n '$($az.a) $($az.v)': $_"; Foto ("96_error_{0}_{1}" -f $s.scena, $n) }
    }
    if ($verificato) { Ev "ok" $n }
    Start-Sleep 0.8
  }
  Start-Sleep 2.0
  Ev "stop"
  # leave a clean desktop for the next scene
  Get-Process notepad -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  try { (New-Object -ComObject Shell.Application).Windows() | ForEach-Object { $_.Quit() } } catch {}
}
