# Cree le cluster local de "production" (k3d) et installe Kyverno, Argo CD et les applications GitOps.
# Usage, depuis la racine du projet, Docker Desktop demarre :
#   powershell -ExecutionPolicy Bypass -File deploy\bootstrap\bootstrap.ps1
# Supprimer le cluster : k3d cluster delete cloud-projet
$ErrorActionPreference = 'Stop'

$Cluster   = 'cloud-projet'
$K3sImage  = 'rancher/k3s:v1.36.8-k3s1@sha256:be6b5f16c4979560eb7a6450470bff646e84e7c1f00d6cfc473c6c0894b2a834'
$Kyverno   = '3.10.0'   # chart kyverno/kyverno (Kyverno v1.20.0)
$ArgoCD    = '10.20.12' # chart argo/argo-cd (Argo CD v3.6.6)
$Ici       = $PSScriptRoot
$Deploy    = Split-Path $Ici -Parent

function Invoke-Etape($Titre, [scriptblock]$Action) {
    Write-Host "`n==> $Titre" -ForegroundColor Cyan
    & $Action
    if ($LASTEXITCODE -and $LASTEXITCODE -ne 0) { throw "Echec : $Titre (code $LASTEXITCODE)" }
}

Invoke-Etape 'Verification de Docker' { docker info --format '{{.ServerVersion}}' | Out-Null }

if (-not (k3d cluster list -o json | ConvertFrom-Json | Where-Object name -eq $Cluster)) {
    # Traefik et metrics-server sont desactives pour economiser la memoire.
    # Le port 8080 de l'hote mene au NodePort 30080 de l'application.
    Invoke-Etape "Creation du cluster k3d '$Cluster'" {
        k3d cluster create $Cluster --image $K3sImage --servers 1 --agents 0 `
            --port '8080:30080@server:0' `
            --k3s-arg '--disable=traefik@server:0' `
            --k3s-arg '--disable=metrics-server@server:0' `
            --wait
    }
} else {
    Write-Host "Le cluster '$Cluster' existe deja."
}
kubectl config use-context "k3d-$Cluster" | Out-Null

Invoke-Etape 'Namespace de l application (Pod Security Standards : restricted)' {
    kubectl create namespace cloud-projet --dry-run=client -o yaml | kubectl apply -f -
    kubectl label namespace cloud-projet --overwrite `
        pod-security.kubernetes.io/enforce=restricted pod-security.kubernetes.io/enforce-version=latest
}

$secretExiste = kubectl get secret cloud-projet-db -n cloud-projet --ignore-not-found -o name
if (-not $secretExiste) {
    Invoke-Etape 'Mot de passe de la base (genere aleatoirement, jamais ecrit dans Git)' {
        $octets = New-Object byte[] 24
        [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($octets)
        $motDePasse = ($octets | ForEach-Object { $_.ToString('x2') }) -join ''
        kubectl create secret generic cloud-projet-db -n cloud-projet --from-literal="password=$motDePasse" | Out-Null
    }
}

Invoke-Etape 'Depots Helm' {
    helm repo add kyverno https://kyverno.github.io/kyverno --force-update | Out-Null
    helm repo add argo https://argoproj.github.io/argo-helm --force-update | Out-Null
    helm repo update kyverno argo | Out-Null
}

Invoke-Etape "Kyverno $Kyverno" {
    helm upgrade --install kyverno kyverno/kyverno --version $Kyverno `
        --namespace kyverno --create-namespace `
        --values "$Ici\kyverno-values.yaml" --wait --timeout 10m
}

Invoke-Etape "Argo CD $ArgoCD" {
    helm upgrade --install argocd argo/argo-cd --version $ArgoCD `
        --namespace argocd --create-namespace `
        --values "$Ici\argocd-values.yaml" --wait --timeout 10m
}

Invoke-Etape 'Applications GitOps (politiques Kyverno + application)' {
    kubectl apply -f "$Deploy\argocd\politiques.yaml"
    kubectl apply -f "$Deploy\argocd\cloud-projet.yaml"
}

$mdp = kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}'
$mdp = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($mdp))
Write-Host "`nTermine." -ForegroundColor Green
Write-Host "  Application : http://localhost:8080  (quelques minutes apres la premiere synchronisation)"
Write-Host "  Argo CD     : kubectl port-forward -n argocd svc/argocd-server 8081:80"
Write-Host "                puis http://localhost:8081 (utilisateur admin, mot de passe : $mdp)"
Write-Host "  Etat        : kubectl get applications -n argocd ; kubectl get pods -n cloud-projet"
