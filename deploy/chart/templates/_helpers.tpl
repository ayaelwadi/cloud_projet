{{- define "cp.image" -}}
{{- if .Values.image.digest -}}
{{ .Values.image.repository }}@{{ .Values.image.digest }}
{{- else if .Values.image.tag -}}
{{ .Values.image.repository }}:{{ .Values.image.tag }}
{{- else -}}
{{ fail "image.digest (ou image.tag pour un test) est obligatoire" }}
{{- end -}}
{{- end -}}

{{- define "cp.labels" -}}
app.kubernetes.io/name: cloud-projet
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}

{{- define "cp.selector" -}}
app.kubernetes.io/name: cloud-projet
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{/* Variables de connexion PostgreSQL, partagées par l'application et la migration. */}}
{{- define "cp.pgEnv" -}}
- name: PGHOST
  value: {{ .Release.Name }}-db
- name: PGDATABASE
  value: {{ .Values.database.name | quote }}
- name: PGUSER
  value: {{ .Values.database.user | quote }}
- name: PGPASSWORD_FILE
  value: /run/secrets/db/password
{{- end -}}

{{/* Le mot de passe est monté en fichier (lecture seule), jamais exposé en variable. */}}
{{- define "cp.secretVolume" -}}
- name: db-secret
  secret:
    secretName: {{ .Values.database.existingSecret }}
    defaultMode: 0440
{{- end -}}

{{- define "cp.secretMount" -}}
- {name: db-secret, mountPath: /run/secrets/db, readOnly: true}
{{- end -}}

{{- define "cp.meta" -}}
namespace: {{ .Release.Namespace }}
labels:
  {{- include "cp.labels" . | nindent 2 }}
{{- end -}}

{{/* Contexte de sécurité commun : profil "restricted" des Pod Security Standards. */}}
{{- define "cp.containerSecurity" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: ["ALL"]
{{- end -}}
