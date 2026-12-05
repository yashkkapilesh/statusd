# Record a terminal demo with vhs (https://github.com/charmbracelet/vhs):
#   vhs docs/demo.tape
Output docs/demo.gif
Set FontSize 16
Set Width 1200
Set Height 720
Set Theme "Catppuccin Mocha"

Type "statusd demo --register exec"
Sleep 400ms
Enter
Sleep 3s
Type "statusd demo --out-dir status-report -q && open status-report/report.html"
Sleep 400ms
Enter
Sleep 3s
