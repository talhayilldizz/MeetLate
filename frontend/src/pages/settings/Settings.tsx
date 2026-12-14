import { useState } from 'react'

import {
  useQuery,
  useMutation,
  useQueryClient,
} from '@tanstack/react-query'

import {
  Languages,
  ArrowLeftRight,
  FileText,
  Save,
  CheckCircle2,
  AlertCircle,
  ShieldCheck,
} from 'lucide-react'

import { getSettings } from '../../api/dashboard'
import { getActiveSession } from '../../api/session'
import { updateSettings } from '../../api/settings'

import type { SettingsUpdate } from '../../types/settings'

import Switch from '../../components/Switch'

import './settings.css'

const languages = [
  { code: 'tr', name: 'Turkish' },
  { code: 'en', name: 'English' },
]

export default function Settings() {
  const queryClient = useQueryClient()

  const [draft, setDraft] =
    useState<SettingsUpdate | null>(null)

  const settings = useQuery({
    queryKey: ['settings'],
    queryFn: getSettings,
  })

  const activeSession = useQuery({
    queryKey: ['sessions', 'active'],
    queryFn: getActiveSession,
    refetchInterval: 5000,
  })

  const mutation = useMutation({
    mutationFn: updateSettings,

    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({
          queryKey: ['settings'],
        }),
        queryClient.invalidateQueries({
          queryKey: ['models', 'status'],
        }),
      ])

      setDraft(null)
    },
  })

  if (settings.isPending) {
    return (
      <div className="page-header">
        <h2>Settings</h2>
        <p>Loading settings...</p>
      </div>
    )
  }

  if (settings.isError || !settings.data) {
    return (
      <div className="page-header">
        <h2>Settings</h2>
        <p>Could not retrieve settings from the backend.</p>
      </div>
    )
  }

  const saved: SettingsUpdate = {
    source_language: settings.data.source_language,
    target_language: settings.data.target_language,
    save_transcript: Number(settings.data.save_transcript),
    auto_generate_report: Number(
      settings.data.auto_generate_report
    ),
  }

  const form = draft ?? saved

  const hasChanges =
    form.source_language !== saved.source_language ||
    form.target_language !== saved.target_language ||
    form.save_transcript !== saved.save_transcript ||
    form.auto_generate_report !== saved.auto_generate_report

  const sameLanguage =
    form.source_language === form.target_language

  const meetingActive =
    activeSession.isSuccess &&
    activeSession.data !== null

  const locked =
    mutation.isPending ||
    !activeSession.isSuccess ||
    meetingActive

  function change(values: Partial<SettingsUpdate>) {
    mutation.reset()

    setDraft({
      ...form,
      ...values,
    })
  }

  function swapLanguages() {
    change({
      source_language: form.target_language,
      target_language: form.source_language,
    })
  }

  function discardChanges() {
    setDraft(null)
    mutation.reset()
  }

  function saveSettings() {
    if (locked || sameLanguage || !hasChanges) {
      return
    }

    mutation.mutate(form)
  }

  return (
    <div className="settings-page">

      <header className="page-header">
        <h2>Settings</h2>
        <p>
          Manage your translation and meeting preferences.
        </p>
      </header>

      {meetingActive && (
        <div className="settings-message warning">
          <AlertCircle size={19} />

          <span>
            Stop your active meeting before changing settings.
          </span>
        </div>
      )}

      {activeSession.isError && (
        <div className="settings-message error">
          <AlertCircle size={19} />

          <span>
            Could not verify the active meeting status.
          </span>
        </div>
      )}

      {/* Translation languages */}

      <section className="settings-card">

        <div className="settings-card-header">

          <div className="settings-card-icon">
            <Languages size={22} />
          </div>

          <div>
            <h3>Translation languages</h3>
            <p>Choose your meeting languages.</p>
          </div>

        </div>

        <div className="settings-divider" />

        <div className="settings-language-grid">

          <div className="settings-field">

            <label htmlFor="source-language">
              Your language
            </label>

            <select
              id="source-language"
              value={form.source_language}
              disabled={locked}
              onChange={(event) =>
                change({
                  source_language: event.target.value,
                })
              }
            >
              {languages.map((language) => (
                <option
                  key={language.code}
                  value={language.code}
                >
                  {language.name}
                </option>
              ))}
            </select>

          </div>

          <button
            type="button"
            className="swap-language-button"
            title="Swap languages"
            aria-label="Swap languages"
            disabled={locked}
            onClick={swapLanguages}
          >
            <ArrowLeftRight size={20} />
          </button>

          <div className="settings-field">

            <label htmlFor="target-language">
              Participant language
            </label>

            <select
              id="target-language"
              value={form.target_language}
              disabled={locked}
              onChange={(event) =>
                change({
                  target_language: event.target.value,
                })
              }
            >
              {languages.map((language) => (
                <option
                  key={language.code}
                  value={language.code}
                >
                  {language.name}
                </option>
              ))}
            </select>

          </div>

        </div>

        {sameLanguage && (
          <p className="settings-validation">
            Source and target languages must be different.
          </p>
        )}

        <p className="settings-helper">
          Incoming and outgoing speech will be translated
          between these two languages.
        </p>

      </section>

      {/* Meeting preferences */}

      <section className="settings-card">

        <div className="settings-card-header">

          <div className="settings-card-icon">
            <FileText size={22} />
          </div>

          <div>
            <h3>Meeting preferences</h3>
            <p>Control how your meeting data is stored.</p>
          </div>

        </div>

        <div className="settings-divider" />

        <div className="settings-option">

          <div>
            <h4>Save transcripts</h4>

            <p>
              Store original and translated conversations
              on your device.
            </p>
          </div>

          <Switch
            label="Save transcripts"
            checked={Boolean(form.save_transcript)}
            disabled={locked}
            onChange={(checked) =>
              change({
                save_transcript: checked ? 1 : 0,

                auto_generate_report: checked
                  ? form.auto_generate_report
                  : 0,
              })
            }
          />

        </div>

        <div className="settings-divider" />

        <div className="settings-option">

          <div>
            <h4>Automatic meeting reports</h4>

            <p>
              Save your preference for automatic reports.
              Report generation is not implemented yet.
            </p>

            {!form.save_transcript && (
              <span className="settings-option-note">
                Requires transcript saving.
              </span>
            )}
          </div>

          <Switch
            label="Automatic meeting reports"
            checked={Boolean(form.auto_generate_report)}
            disabled={locked || !form.save_transcript}
            onChange={(checked) =>
              change({
                auto_generate_report: checked ? 1 : 0,
              })
            }
          />

        </div>

      </section>

      {/* Privacy */}

      <div className="settings-privacy">

        <ShieldCheck size={25} />

        <div>
          <h4>Local data storage</h4>
          <p>
            Your settings and saved transcripts
            remain on your device.
          </p>
        </div>

      </div>

      {/* Feedback */}

      {mutation.isSuccess && (
        <div className="settings-message success">
          <CheckCircle2 size={19} />
          <span>Settings saved successfully.</span>
        </div>
      )}

      {mutation.isError && (
        <div className="settings-message error">
          <AlertCircle size={19} />
          <span>{mutation.error.message}</span>
        </div>
      )}

      {/* Actions */}

      <div className="settings-actions">

        <span className="settings-change-status">
          {hasChanges
            ? 'You have unsaved changes.'
            : 'All changes saved.'}
        </span>

        <button
          type="button"
          className="settings-button secondary"
          disabled={!hasChanges || mutation.isPending}
          onClick={discardChanges}
        >
          Discard changes
        </button>

        <button
          type="button"
          className="settings-button primary"
          disabled={locked || !hasChanges || sameLanguage}
          onClick={saveSettings}
        >
          <Save size={17} />

          {mutation.isPending
            ? 'Saving...'
            : 'Save settings'}
        </button>

      </div>

    </div>
  )
}
