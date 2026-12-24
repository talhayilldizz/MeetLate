import {
  useQuery,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'

import {
  Cpu,
  MemoryStick,
  Monitor,
  Download,
  Trash2,
  RefreshCw,
  Check,
  Lock,
  AudioLines,
  Languages,
  Mic,
  BrainCircuit,
} from 'lucide-react'

import {
  getModelInventory,
  getHardware,
  getModelStatus,
  getDownloads,
  downloadModel,
  cancelDownload,
  deleteModel,
  selectModel,
  preloadModels,
} from '../../api/models'

import type {
  ModelCategory,
  ModelDownload,
} from '../../types/model'

import './models.css'


const categories = [
  {
    id: 'stt',
    title: 'Speech Recognition',
    icon: AudioLines,
  },
  {
    id: 'translation',
    title: 'Translation',
    icon: Languages,
  },
  {
    id: 'tts',
    title: 'Voice Synthesis',
    icon: Mic,
  },
  {
    id: 'agent',
    title: 'Meeting Intelligence',
    icon: BrainCircuit,
  },
] satisfies {
  id: ModelCategory
  title: string
  icon: typeof AudioLines
}[]


type ModelAction =
  | { type: 'download'; id: string }
  | { type: 'cancel'; id: string }
  | { type: 'delete'; id: string }
  | { type: 'select'; name: string }
  | { type: 'preload' }


function formatBytes(bytes: number | null | undefined) {

  if (bytes == null) return '—'

  if (bytes >= 1_000_000_000) {
    return `${(bytes / 1_000_000_000).toFixed(2)} GB`
  }

  return `${(bytes / 1_000_000).toFixed(2)} MB`
}


function formatRam(bytes: number | undefined) {

  if (bytes == null) return '—'

  return `${(bytes / 1024 ** 3).toFixed(2)} GiB`
}


function isActiveDownload(download: ModelDownload) {

  return [
    'pending',
    'downloading',
    'cancelling',
  ].includes(download.status)
}


function DownloadProgress({
  download,
}: {
  download: ModelDownload
}) {

  const progress = download.progress

  return (

    <div className="mm-progress-container">

      <div className="mm-progress-header">

        <span>{download.message}</span>

        <strong>
          {progress == null
            ? formatBytes(download.downloaded_bytes)
            : `${progress.toFixed(1)}%`}
        </strong>

      </div>

      <progress
        max={100}
        value={
          progress == null
            ? undefined
            : Math.min(100, Math.max(0, progress))
        }
        aria-label="Model download progress"
      />

      <small>
        {formatBytes(download.downloaded_bytes)}
        {download.total_bytes != null &&
          ` / ${formatBytes(download.total_bytes)}`}
      </small>

    </div>

  )
}


export default function Models() {

  const queryClient = useQueryClient()

  // Model inventory
  const inventoryQuery = useQuery({
    queryKey: ['models', 'inventory'],
    queryFn: getModelInventory,
    refetchInterval: 4000,
  })

  // Hardware information
  const hardwareQuery = useQuery({
    queryKey: ['models', 'hardware'],
    queryFn: getHardware,
    refetchInterval: 15000,
  })

  // Model runtime status
  const statusQuery = useQuery({
    queryKey: ['models', 'status'],
    queryFn: getModelStatus,
    refetchInterval: 2000,
  })

  // Download history and progress
  const downloadsQuery = useQuery({
    queryKey: ['models', 'downloads'],
    queryFn: getDownloads,
    refetchInterval: 1500,
  })


  const action = useMutation({

    mutationFn: async (data: ModelAction) => {

      switch (data.type) {

        case 'download':
          await downloadModel(data.id)
          break

        case 'cancel':
          await cancelDownload(data.id)
          break

        case 'delete':
          await deleteModel(data.id)
          break

        case 'select':
          await selectModel(data.name)
          break

        case 'preload':
          await preloadModels(true)
          break

      }
    },

    onSettled: async () => {

      // Settings ve diğer sayfalar da güncellensin.
      await queryClient.invalidateQueries()

    },

  })


  const models = inventoryQuery.data ?? []
  const hardware = hardwareQuery.data
  const runtime = statusQuery.data
  const downloads = downloadsQuery.data ?? []

  const activeDownload = downloads.find(
    isActiveDownload
  )

  const busy =
    Boolean(activeDownload) ||
    action.isPending ||
    runtime?.status === 'loading' ||
    runtime?.status === 'unloading' ||
    !downloadsQuery.isSuccess ||
    !statusQuery.isSuccess


  function refresh() {

    void queryClient.invalidateQueries({
      queryKey: ['models'],
    })

  }


  function handleDelete(
    modelId: string,
    modelName: string
  ) {

    const confirmed = window.confirm(
      `Delete ${modelName}? You will need to download it again.`
    )

    if (confirmed) {
      action.mutate({
        type: 'delete',
        id: modelId,
      })
    }

  }


  return (

    <div className="mm-page">

      {/* Page header */}

      <header className="mm-header">

        <div>
          <h1>Model Management</h1>
          <p>Manage your local AI models and resources.</p>
        </div>

        <button
          className="mm-button mm-secondary"
          onClick={refresh}
        >
          <RefreshCw size={16} />
          Refresh
        </button>

      </header>


      {/* Hardware information */}

      <section className="mm-hardware-grid">

        <div className="mm-hardware-card">

          <Cpu size={21} />

          <span>CPU Threads</span>

          <strong>
            {hardware?.cpu_logical_cores ?? '—'}
          </strong>

          <small>
            {hardware?.cpu_physical_cores ?? '—'}
            {' '}reported physical cores
          </small>

        </div>

        <div className="mm-hardware-card">

          <MemoryStick size={21} />

          <span>Backend Memory</span>

          <strong>
            {formatRam(hardware?.ram_total_bytes)}
          </strong>

          <small>
            {formatRam(hardware?.ram_available_bytes)}
            {' '}available
          </small>

        </div>

        <div className="mm-hardware-card">

          <Monitor size={21} />

          <span>GPU</span>

          <strong>
            {!hardware
              ? '—'
              : hardware.gpu_status === 'available'
                ? hardware.gpus.length
                : 'Unknown'}
          </strong>

          <small>
            {hardware?.gpus
              .map(gpu => gpu.name)
              .join(', ') ||
              'GPU visibility not confirmed'}
          </small>

        </div>

      </section>

      {hardwareQuery.isError && (
        <div className="mm-notice">
          Hardware information could not be retrieved.
        </div>
      )}


      {/* Runtime status */}

      <section className="mm-runtime">

        <div>

          <span>Runtime status</span>

          <strong
            className={`mm-status mm-${runtime?.status ?? 'unknown'}`}
          >
            {runtime?.status ?? 'unknown'}
          </strong>

          <small>
            {runtime?.configuration
              ? `${runtime.configuration.stt_model} · ${runtime.configuration.llm_model}`
              : 'No ready configuration'}
          </small>

          {runtime?.error && (
            <p className="mm-error-text">
              {runtime.error}
            </p>
          )}

        </div>

        <button
          className="mm-button mm-primary"
          disabled={busy}
          onClick={() =>
            action.mutate({ type: 'preload' })
          }
        >
          <RefreshCw size={16} />
          Prepare Models
        </button>

      </section>


      {/* Errors */}

      {action.isError && (
        <div className="mm-error" role="alert">
          {action.error.message}
        </div>
      )}

      {(inventoryQuery.isError ||
        downloadsQuery.isError ||
        statusQuery.isError) && (
        <div className="mm-error" role="alert">
          Some model information could not be retrieved.
          Refresh the page or check the backend.
        </div>
      )}


      {/* Active download */}

      {activeDownload && (

        <section className="mm-section mm-active-download">

          <div className="mm-section-header">

            <div>

              <h2>Active Download</h2>

              <p>{activeDownload.model_name}</p>

            </div>

            <button
              className="mm-button mm-secondary"
              disabled={
                activeDownload.status === 'cancelling' ||
                action.isPending
              }
              onClick={() =>
                action.mutate({
                  type: 'cancel',
                  id: activeDownload.id,
                })
              }
            >
              Cancel
            </button>

          </div>

          <DownloadProgress download={activeDownload} />

        </section>

      )}


      {/* Model categories */}

      {inventoryQuery.isPending && (
        <div className="mm-notice">
          Loading model inventory...
        </div>
      )}

      {categories.map(({ id, title, icon: Icon }) => {

        const items = models.filter(
          model => model.category === id
        )

        if (items.length === 0) return null

        return (

          <section
            className="mm-section"
            key={id}
          >

            <div className="mm-section-header">

              <h2>{title}</h2>

              <span>{items.length} models</span>

            </div>

            {items.map(model => {

              const installed =
                model.status === 'installed'

              const downloading =
                activeDownload?.model_id === model.id

              return (

                <div
                  className="mm-model-row"
                  key={model.id}
                >

                  <div className="mm-model-icon">
                    <Icon size={22} />
                  </div>

                  <div className="mm-model-info">

                    <h3>{model.name}</h3>

                    <p>{model.description}</p>

                    <div className="mm-model-meta">

                      <span>
                        {formatBytes(model.size_bytes)}
                      </span>

                      <span>{model.provider}</span>

                      <span
                        className={`mm-status mm-${model.status}`}
                      >
                        {model.status}
                      </span>

                    </div>

                  </div>

                  <div className="mm-model-actions">

                    {downloading ? (

                      <span className="mm-status mm-loading">
                        {activeDownload?.status}
                      </span>

                    ) : model.status === 'missing' ? (

                      <button
                        className="mm-button mm-primary"
                        disabled={busy}
                        onClick={() =>
                          action.mutate({
                            type: 'download',
                            id: model.id,
                          })
                        }
                      >
                        <Download size={15} />
                        Download
                      </button>

                    ) : installed && model.required ? (

                      <span className="mm-required">
                        <Lock size={14} />
                        Required
                      </span>

                    ) : installed && model.selected ? (

                      <span className="mm-selected">
                        <Check size={15} />
                        Selected
                      </span>

                    ) : installed && model.selectable ? (

                      <button
                        className="mm-button mm-primary"
                        disabled={busy}
                        onClick={() =>
                          action.mutate({
                            type: 'select',
                            name: model.model_name,
                          })
                        }
                      >
                        Select
                      </button>

                    ) : null}


                    {/* Optional model deletion */}

                    {!model.required &&
                      !model.selected &&
                      model.selectable &&
                      (
                        installed ||
                        model.status === 'incomplete'
                      ) && (

                        <button
                          className="mm-button mm-delete"
                          disabled={busy}
                          title={`Delete ${model.name}`}
                          aria-label={`Delete ${model.name}`}
                          onClick={() =>
                            handleDelete(
                              model.id,
                              model.name
                            )
                          }
                        >
                          <Trash2 size={17} />
                        </button>

                      )}

                  </div>

                </div>

              )

            })}

          </section>

        )

      })}


      {/* Download history */}

      <section className="mm-section">

        <div className="mm-section-header">

          <h2>Download History</h2>

          <span>{downloads.length} records</span>

        </div>

        {downloadsQuery.isSuccess &&
          downloads.length === 0 && (

            <div className="mm-notice">
              No download history yet.
            </div>

          )}

        {downloads.slice(0, 10).map(download => (

          <div
            className="mm-history-row"
            key={download.id}
          >

            <div>

              <strong>{download.model_name}</strong>

              <small>
                {new Date(
                  download.started_at
                ).toLocaleString()}
              </small>

              {download.error && (
                <p className="mm-error-text">
                  {download.error}
                </p>
              )}

              {download.history_error && (
                <p className="mm-error-text">
                  {download.history_error}
                </p>
              )}

            </div>

            <div className="mm-history-result">

              <span
                className={`mm-status mm-${download.status}`}
              >
                {download.status}
              </span>

              <small>
                {formatBytes(download.downloaded_bytes)}
              </small>

            </div>

          </div>

        ))}

      </section>

    </div>

  )

}