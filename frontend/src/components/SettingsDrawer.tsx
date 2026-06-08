import React, { useCallback, useEffect, useState } from 'react'
import { Drawer, Select, Input, Button, message, Divider } from 'antd'
import type { ImageProvider, LLMProvider, SettingsData } from '@/types'
import { getSettings, saveSettings, testSettings } from '@/services/settingsService'

interface SettingsDrawerProps {
  open: boolean
  onClose: () => void
}

const LLM_OPTIONS: { value: LLMProvider; label: string }[] = [
  { value: 'bailian', label: '百炼' },
  { value: 'openai', label: 'OpenAI' },
  { value: 'deepseek', label: 'DeepSeek' },
]

const IMAGE_OPTIONS: { value: ImageProvider; label: string }[] = [
  { value: 'doubao', label: '豆包' },
  { value: 'bailian', label: '百炼' },
]

const SettingsDrawer: React.FC<SettingsDrawerProps> = ({ open, onClose }) => {
  const [loading, setLoading] = useState(false)
  const [testing, setTesting] = useState(false)
  const [testResults, setTestResults] = useState<Record<string, string>>({})

  const [llmProvider, setLlmProvider] = useState<LLMProvider>('bailian')
  const [llmBaseUrl, setLlmBaseUrl] = useState('')
  const [llmModel, setLlmModel] = useState('')
  const [llmApiKey, setLlmApiKey] = useState('')

  const [imageProvider, setImageProvider] = useState<ImageProvider>('doubao')
  const [imageModel, setImageModel] = useState('')
  const [imageApiKey, setImageApiKey] = useState('')

  const [searchApiKey, setSearchApiKey] = useState('')

  const loadSettings = useCallback(async () => {
    setLoading(true)
    try {
      const res = await getSettings()
      if (res.code === 200) {
        const d: SettingsData = res.data
        setLlmProvider(d.llm_provider)
        setLlmBaseUrl(d.llm_base_url)
        setLlmModel(d.llm_model)
        setImageProvider(d.image_provider)
        setImageModel(d.image_model)
        if (d.llm_api_key_set) setLlmApiKey('••••••••')
        if (d.image_api_key_set) setImageApiKey('••••••••')
        if (d.search_api_key_set) setSearchApiKey('••••••••')
      }
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (open) void loadSettings()
  }, [open, loadSettings])

  const handleSave = useCallback(async () => {
    setLoading(true)
    try {
      const body: Record<string, string> = {
        llm_provider: llmProvider,
        llm_base_url: llmBaseUrl,
        llm_model: llmModel,
        image_provider: imageProvider,
        image_model: imageModel,
      }
      if (llmApiKey && !llmApiKey.includes('•')) body.llm_api_key = llmApiKey
      if (imageApiKey && !imageApiKey.includes('•')) body.image_api_key = imageApiKey
      if (searchApiKey && !searchApiKey.includes('•')) body.search_api_key = searchApiKey

      const res = await saveSettings(body)
      if (res.code === 200) {
        message.success('保存成功')
      } else {
        message.error(res.message)
      }
    } catch {
      message.error('保存失败')
    } finally {
      setLoading(false)
    }
  }, [llmProvider, llmBaseUrl, llmModel, llmApiKey, imageProvider, imageModel, imageApiKey, searchApiKey])

  const handleTest = useCallback(async () => {
    setTesting(true)
    setTestResults({})
    try {
      const res = await testSettings({ targets: ['llm', 'image', 'search'] })
      if (res.code === 200) {
        const results: Record<string, string> = {}
        if (res.data.llm) results.llm = res.data.llm.ok ? `LLM：${res.data.llm.message}` : `LLM：${res.data.llm.message}`
        if (res.data.image) results.image = res.data.image.ok ? `配图：${res.data.image.message}` : `配图：${res.data.image.message}`
        if (res.data.search) results.search = res.data.search.ok ? `检索：${res.data.search.message}` : `检索：${res.data.search.message}`
        setTestResults(results)
      }
    } catch {
      message.error('测试失败')
    } finally {
      setTesting(false)
    }
  }, [])

  return (
    <Drawer
      title="系统设置"
      placement="right"
      width={480}
      open={open}
      onClose={onClose}
      footer={
        <div style={{ display: 'flex', gap: 12 }}>
          <Button type="primary" loading={loading} onClick={() => void handleSave()}>
            保存
          </Button>
          <Button loading={testing} onClick={() => void handleTest()}>
            测试连接
          </Button>
        </div>
      }
    >
      <div className="form-section" style={{ fontSize: 15, fontWeight: 600, marginBottom: 12, paddingBottom: 8, borderBottom: '1px solid var(--color-border)' }}>
        主 LLM
      </div>
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 6 }}>供应商</label>
        <Select
          style={{ width: '100%' }}
          value={llmProvider}
          onChange={setLlmProvider}
          options={LLM_OPTIONS}
        />
      </div>
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 6 }}>Base URL</label>
        <Input value={llmBaseUrl} onChange={(e) => setLlmBaseUrl(e.target.value)} placeholder="https://..." />
      </div>
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 6 }}>Model</label>
        <Input value={llmModel} onChange={(e) => setLlmModel(e.target.value)} placeholder="模型名称" />
      </div>
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 6 }}>API Key</label>
        <Input.Password value={llmApiKey} onChange={(e) => setLlmApiKey(e.target.value)} placeholder="请输入" />
      </div>

      <div className="form-section" style={{ fontSize: 15, fontWeight: 600, margin: '24px 0 12px', paddingBottom: 8, borderBottom: '1px solid var(--color-border)' }}>
        配图模型
      </div>
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 6 }}>供应商</label>
        <Select
          style={{ width: '100%' }}
          value={imageProvider}
          onChange={setImageProvider}
          options={IMAGE_OPTIONS}
        />
      </div>
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 6 }}>Model</label>
        <Input value={imageModel} onChange={(e) => setImageModel(e.target.value)} placeholder="模型名称" />
      </div>
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 6 }}>API Key</label>
        <Input.Password value={imageApiKey} onChange={(e) => setImageApiKey(e.target.value)} placeholder="请输入" />
      </div>

      <div className="form-section" style={{ fontSize: 15, fontWeight: 600, margin: '24px 0 12px', paddingBottom: 8, borderBottom: '1px solid var(--color-border)' }}>
        联网检索
      </div>
      <div style={{ marginBottom: 20 }}>
        <label style={{ display: 'block', fontSize: 13, fontWeight: 500, marginBottom: 6 }}>博查 API Key</label>
        <Input.Password value={searchApiKey} onChange={(e) => setSearchApiKey(e.target.value)} placeholder="请输入" />
      </div>

      {Object.keys(testResults).length > 0 && (
        <>
          <Divider />
          <div>
            {Object.values(testResults).map((r, i) => (
              <p key={i} style={{ fontSize: 13, marginBottom: 4 }}>{r}</p>
            ))}
          </div>
        </>
      )}
    </Drawer>
  )
}

export default SettingsDrawer
