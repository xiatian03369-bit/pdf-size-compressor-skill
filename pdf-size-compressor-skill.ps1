param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Arguments)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
python "$root\scripts\compress_pdf.py" @Arguments
