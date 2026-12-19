$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Review its settings before continuing."
}

$python = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    py -3 -m venv "venv"
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to create the Python virtual environment."
    }
}

& $python -m pip install -r "requirements.txt"
if ($LASTEXITCODE -ne 0) {
    throw "Unable to install project dependencies."
}

& $python manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) {
    throw "Database migrations failed. Check the database settings in .env."
}

$superuserOutput = & $python manage.py shell --verbosity 0 -c "from django.contrib.auth import get_user_model; print(get_user_model().objects.filter(is_superuser=True).count())"
if ($LASTEXITCODE -ne 0) {
    throw "Unable to check for an existing superuser."
}
$superuserCount = [string]($superuserOutput | Select-Object -Last 1)
if ($superuserCount.Trim() -eq "0") {
    & $python manage.py createsuperuser
    if ($LASTEXITCODE -ne 0) {
        throw "Superuser creation failed."
    }
} elseif ($superuserCount.Trim() -match '^\d+$') {
    Write-Host "An existing superuser was found; skipping account creation."
} else {
    throw "Unable to determine whether a superuser already exists."
}

& $python manage.py collectstatic --noinput
if ($LASTEXITCODE -ne 0) {
    throw "Static file collection failed."
}

Write-Host "Setup complete. Start local development with: .\venv\Scripts\python.exe manage.py runserver"
