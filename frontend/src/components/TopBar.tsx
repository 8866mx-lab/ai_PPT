import React from 'react'
import styles from './TopBar.module.css'

interface TopBarProps {
  title?: string
}

const TopBar: React.FC<TopBarProps> = ({ title }) => {
  return (
    <header className={styles.topbar}>
      <div className={styles.topbarLeft} />
      <div className={styles.topbarTitle}>{title || ''}</div>
    </header>
  )
}

export default TopBar
