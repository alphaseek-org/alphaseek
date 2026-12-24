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
{{- /* The Hermes container of one intent run, used by the Argo workflow steps. Takes a dict with root, name (the intent) and optionally args (default: a7k/exec/run.sh NAME), containerName (default hermes) and inputFrom (an intent whose reports are mounted read-only at /opt/inputs/NAME). */ -}}
{{- define "alphaseek.intentContainer" -}}
{{- $root := .root -}}
{{- $intent := index $root.Values.intents .name -}}
{{- if not $intent }}{{ fail (printf "%s is not under intents" .name) }}{{ end -}}
{{- if ne $intent.agent "hermes" }}{{ fail (printf "intents.%s.agent must be hermes" .name) }}{{ end -}}
{{- if not $intent.models }}{{ fail (printf "intents.%s.models needs at least one model" .name) }}{{ end -}}
{{- $args := .args | default (list "/opt/alphaseek/a7k/exec/run.sh" .name) -}}
name: {{ .containerName | default "hermes" }}
image: "{{ $root.Values.image.hermes }}:{{ $root.Values.image.tag }}"
imagePullPolicy: {{ $root.Values.image.pullPolicy }}
# The image entrypoint runs a bare command as the hermes user.
args: {{ toJson $args }}
env:
  # every run of this release shares one Flame sandbox and one session, named after it
  - {name: ALPHASEEK_FLAME_ID, value: {{ printf "%s-%s" $root.Release.Namespace $root.Release.Name | quote }}}
  - {name: ALPHASEEK_SANDBOX_IMAGE, value: {{ $root.Values.flame.sandboxImage | quote }}}
  {{- with $root.Values.support.email }}
  - {name: ALPHASEEK_SUPPORT_EMAIL, value: {{ . | quote }}}
  {{- end }}
  {{- with $root.Values.flame.maxInstances }}
  - {name: ALPHASEEK_MAX_INSTANCES, value: {{ . | quote }}}
  {{- end }}
  {{- include "alphaseek.flameTlsEnv" $root | nindent 2 }}
  {{- with $root.Values.flame.endpoint }}
  - {name: FLAME_ENDPOINT, value: {{ . | quote }}}
  {{- end }}
  {{- with $root.Values.flame.cacheEndpoint }}
  - {name: FLAME_CACHE_ENDPOINT, value: {{ . | quote }}}
  {{- end }}
  - name: ALPHASEEK_LLM_API_KEY
    valueFrom: {secretKeyRef: {name: {{ $root.Release.Name }}-tokens, key: llm-api-key-{{ first $intent.models }}}}
  {{- range rest $intent.models }}
  - name: {{ include "alphaseek.modelKeyEnv" . }}
    valueFrom: {secretKeyRef: {name: {{ $root.Release.Name }}-tokens, key: llm-api-key-{{ . }}}}
  {{- end }}
  - name: ALPHASEEK_MCP_TOKEN
    valueFrom: {secretKeyRef: {name: {{ $root.Release.Name }}-tokens, key: ALPHASEEK_MCP_TOKEN}}
  {{- range .extraEnv }}
  - {{ toJson . }}
  {{- end }}
{{- $resources := $intent.resources }}
{{- with .resources }}{{ $resources = mustMergeOverwrite (deepCopy $intent.resources) . }}{{ end }}
resources: {{- toYaml $resources | nindent 2 }}
volumeMounts:
  {{- if $root.Values.flame.tlsSecret }}
  - {name: flame-tls, mountPath: /etc/flame/tls, readOnly: true}
  {{- end }}
  - {name: data, mountPath: /opt/data}
  - {name: hermes-config, mountPath: /etc/alphaseek/hermes, readOnly: true}
  {{- with .inputFrom }}
  # the report directory of the intent run before this one in the workflow: report/<intent>/ of this run's workspace. It is
  # read-only unless inputWritable is set (the evaluation writes next to the run it evaluates)
  - {name: input-{{ . }}, mountPath: /opt/data/workspace/report/{{ . }}, subPath: workspace/report/{{ . }}, readOnly: {{ not $.inputWritable }}}
  {{- end }}
{{- end -}}
{{- /* The volumes of that container. Takes a dict with root, name (the intent) and optionally inputFrom, inputWritable and configSuffix (-cpu: the config of the workflow without GPU). */ -}}
{{- define "alphaseek.intentVolumes" -}}
{{- with .root.Values.flame.tlsSecret }}
- name: flame-tls
  secret: {secretName: {{ . | quote }}}
{{- end }}
- name: data
  persistentVolumeClaim:
    claimName: {{ .root.Release.Name }}-{{ .name }}-data
- name: hermes-config
  configMap:
    name: {{ .root.Release.Name }}-{{ .name }}-hermes{{ .configSuffix | default "" }}
{{- with .inputFrom }}
- name: input-{{ . }}
  persistentVolumeClaim:
    claimName: {{ $.root.Release.Name }}-{{ . }}-data
    readOnly: {{ not $.inputWritable }}
{{- end }}
{{- end -}}
{{- /* The environment variable that holds the API key of a fallback model: ALPHASEEK_LLM_API_KEY_<NAME>. */ -}}
{{- define "alphaseek.modelKeyEnv" -}}
ALPHASEEK_LLM_API_KEY_{{ regexReplaceAll "[^A-Za-z0-9]" . "_" | upper }}
{{- end -}}
{{- /* The steps of one stage of the workflow run side by side and mount the same ReadWriteOnce reports volume, which can only be done from one node: this puts a pod on the node of the other pods of its workflow. The first pod of a stage matches its own label, so it is placed freely. */ -}}
{{- define "alphaseek.sameNodeAsWorkflow" -}}
podAffinity:
  requiredDuringSchedulingIgnoredDuringExecution:
    - topologyKey: kubernetes.io/hostname
      labelSelector:
        matchLabels:
          workflows.argoproj.io/workflow: {{ "{{workflow.name}}" | quote }}
{{- end -}}

{{- define "alphaseek.flameTlsEnv" -}}
{{- if .Values.flame.tlsSecret }}
- {name: FLAME_CA_FILE, value: /etc/flame/tls/ca.crt}
- {name: FLAME_CERT_FILE, value: /etc/flame/tls/tls.crt}
- {name: FLAME_KEY_FILE, value: /etc/flame/tls/tls.key}
{{- end }}
{{- end }}
