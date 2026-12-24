{{- define "alphaseek.labels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end -}}
{{- define "alphaseek.componentLabels" -}}
app.kubernetes.io/name: {{ .root.Chart.Name }}
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .name }}
app.kubernetes.io/managed-by: {{ .root.Release.Service }}
{{- end -}}
{{- define "alphaseek.selector" -}}
app.kubernetes.io/instance: {{ .root.Release.Name }}
app.kubernetes.io/component: {{ .name }}
{{- end -}}
{{- /* The environment variable that holds the API key of a fallback model: ALPHASEEK_LLM_API_KEY_<NAME>. */ -}}
{{- define "alphaseek.modelKeyEnv" -}}
ALPHASEEK_LLM_API_KEY_{{ regexReplaceAll "[^A-Za-z0-9]" . "_" | upper }}
{{- end -}}
