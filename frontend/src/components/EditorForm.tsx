import { useId, useLayoutEffect, useRef, useState, type ComponentProps, type ReactNode } from 'react'
import { flushSync } from 'react-dom'
import { Button, Disclosure, DisclosurePanel, Heading } from 'react-aria-components'
import { useI18n } from '../i18n/LocaleProvider.tsx'
import styles from './EditControls.module.css'

type Control = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement

function isControl(element: Element): element is Control {
  return element instanceof HTMLInputElement || element instanceof HTMLSelectElement || element instanceof HTMLTextAreaElement
}

function reveal(control: Control) {
  const ancestors: HTMLElement[] = []
  for (let parent = control.parentElement; parent; parent = parent.parentElement) {
    if (parent.matches('details, [data-editor-section]')) ancestors.unshift(parent)
  }
  flushSync(() => {
    for (const parent of ancestors) {
      if (parent instanceof HTMLDetailsElement) parent.open = true
      else parent.dispatchEvent(new Event('editor-reveal'))
    }
  })
  control.focus({ preventScroll: true })
  control.scrollIntoView?.({ block: 'nearest' })
}

/** Domain validators can identify a field without reverse-matching its label. */
export function rejectEditorField(form: HTMLFormElement, name: string, message: string) {
  const control = form.elements.namedItem(name)
  if (!(control instanceof Element) || !isControl(control)) return
  control.setCustomValidity(message)
  control.dispatchEvent(new Event('invalid'))
}

/** Validate mounted controls even when hidden by a disclosure, before submission. */
export function EditorForm({ onSubmit, onInputCapture, children, className = styles.form, ...props }: ComponentProps<'form'>) {
  const { t } = useI18n()
  const errorId = useId()
  const [message, setMessage] = useState<string | null>(null)
  const invalid = useRef<Control | null>(null)
  const description = useRef<string | null>(null)
  const form = useRef<HTMLFormElement | null>(null)
  useLayoutEffect(() => { form.current?.querySelector<HTMLElement>('input:not([disabled]), select:not([disabled]), textarea:not([disabled])')?.focus() }, [])
  const clear = () => {
    if (invalid.current) {
      invalid.current.setCustomValidity('')
      invalid.current.removeAttribute('aria-invalid')
      if (description.current === null) invalid.current.removeAttribute('aria-describedby')
      else invalid.current.setAttribute('aria-describedby', description.current)
    }
    invalid.current = null
    setMessage(null)
  }
  const report = (control: Control) => {
    const text = control.validity.customError ? control.validationMessage
      : control instanceof HTMLInputElement && control.type === 'date' ? t('begehungen.invalidDate')
        : control.validity.valueMissing ? t('edit.requiredField')
        : control instanceof HTMLInputElement && control.type === 'number' ? t('edit.invalidNumber') : control.validationMessage
    if (invalid.current !== control) description.current = control.getAttribute('aria-describedby')
    invalid.current = control
    control.setAttribute('aria-invalid', 'true')
    control.setAttribute('aria-describedby', [description.current, errorId].filter(Boolean).join(' '))
    flushSync(() => setMessage(text))
    reveal(control)
  }
  return <form {...props} ref={form} className={className} noValidate
    onInvalidCapture={(event) => { event.preventDefault(); if (event.target instanceof Element && isControl(event.target)) report(event.target) }}
    onInputCapture={(event) => { clear(); onInputCapture?.(event) }}
    onSubmit={(event) => {
      event.preventDefault()
      clear()
      const controls = Array.from(event.currentTarget.elements).filter(isControl)
      // React updates the value attribute, which is the native step base when
      // no min is set. Check integer inputs explicitly rather than trusting it.
      const control = controls.find((element) => {
        if (!element.willValidate) return false
        if (element instanceof HTMLInputElement && element.type === 'number' && element.step !== 'any' && element.value !== '' && !Number.isSafeInteger(Number(element.value))) {
          element.setCustomValidity(t('edit.invalidNumber'))
        }
        return !element.validity.valid
      })
      if (control && isControl(control)) report(control)
      else onSubmit?.(event)
    }}>
    {children}
    {message ? <p id={errorId} className={styles.error} role="alert">{message}</p> : null}
  </form>
}

export function EditorSection({ title, children, defaultExpanded = false }: { title: string; children: ReactNode; defaultExpanded?: boolean }) {
  const [expanded, setExpanded] = useState(defaultExpanded)
  return <Disclosure className={styles.disclosure} isExpanded={expanded} onExpandedChange={setExpanded}
    data-editor-section="" ref={(element) => {
      if (!element) return
      const open = setExpanded.bind(null, true)
      element.addEventListener('editor-reveal', open)
      return () => element.removeEventListener('editor-reveal', open)
    }}>
    <Heading><Button slot="trigger" className={styles.sectionButton}><span aria-hidden="true">{expanded ? '-' : '+'}</span> {title}</Button></Heading>
    <DisclosurePanel className={styles.sectionBody}>{children}</DisclosurePanel>
  </Disclosure>
}
