import React from 'react'
import styles from './ClarifyNextStepPreview.module.css'

const STEPS = [
  { title: '下一步：生成大纲', detail: '根据确认后的需求整理页面结构' },
  { title: '之后：生成主题样式', detail: '确定配色与样页风格' },
  { title: '最后：逐页生成 HTML 幻灯片', detail: '每页可预览与复制代码' },
]

const ClarifyNextStepPreview: React.FC = () => {
  return (
    <div className={styles.wrap}>
      <p className={styles.lead}>确认需求后，这里会生成大纲预览。</p>
      <h3 className={styles.title}>后续步骤</h3>
      <ol className={styles.list}>
        {STEPS.map((step) => (
          <li key={step.title} className={styles.item}>
            <strong>{step.title}</strong>
            <span>{step.detail}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}

export default ClarifyNextStepPreview
