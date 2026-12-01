// Author: Amol Navgire
import { Link } from 'react-router-dom'
import { ArrowRight, Plug, Users, Workflow } from 'lucide-react'

type Props = {
  title: string
  section: string
  description: string
  status: string
  icon: 'workflow' | 'team' | 'integrations'
  actionLabel?: string
  actionPath?: string
}

const icons = { workflow: Workflow, team: Users, integrations: Plug }

export default function ShellPlaceholderPage({ title, section, description, status, icon, actionLabel, actionPath }: Props) {
  const Icon = icons[icon]
  return (
    <div className="page shell-placeholder-page">
      <header className="page-header">
        <div><p className="eyebrow">{section}</p><h1>{title}</h1><p className="muted">{description}</p></div>
      </header>
      <section className="panel shell-placeholder-card">
        <span className="shell-placeholder-icon"><Icon size={24}/></span>
        <div className="shell-placeholder-copy">
          <span className="coming-soon-label">IN PROGRESS</span>
          <h2>This workspace is taking shape</h2>
          <p>{status}</p>
          {actionLabel && actionPath && <Link className="secondary icon-text" to={actionPath}>{actionLabel}<ArrowRight size={15}/></Link>}
        </div>
      </section>
    </div>
  )
}
