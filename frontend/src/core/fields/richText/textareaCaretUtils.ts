export interface SlashTriggerRange {
  query: string
  replaceStart: number
  replaceEnd: number
}

export function getActiveSlashSuggestion(
  value: string,
  cursor: number,
): SlashTriggerRange | null {
  const before = value.slice(0, cursor)
  const slashMatch = before.match(/\/([^\s]*)$/)
  if (!slashMatch) {
    return null
  }

  const query = slashMatch[1] ?? ''
  return {
    query,
    replaceStart: cursor - query.length - 1,
    replaceEnd: cursor,
  }
}

export function getCaretCoordinates(
  textarea: HTMLTextAreaElement,
  position: number,
): { top: number; left: number } {
  const style = window.getComputedStyle(textarea)
  const div = document.createElement('div')
  const properties = [
    'boxSizing',
    'width',
    'fontFamily',
    'fontSize',
    'fontWeight',
    'fontStyle',
    'letterSpacing',
    'textTransform',
    'wordSpacing',
    'textIndent',
    'paddingTop',
    'paddingRight',
    'paddingBottom',
    'paddingLeft',
    'borderTopWidth',
    'borderRightWidth',
    'borderBottomWidth',
    'borderLeftWidth',
    'lineHeight',
  ] as const

  div.style.position = 'absolute'
  div.style.visibility = 'hidden'
  div.style.whiteSpace = 'pre-wrap'
  div.style.wordWrap = 'break-word'
  div.style.overflow = 'hidden'

  for (const property of properties) {
    div.style[property] = style[property]
  }

  div.style.width = `${textarea.clientWidth}px`
  div.textContent = textarea.value.slice(0, position)

  const marker = document.createElement('span')
  marker.textContent = textarea.value.slice(position) || '.'
  div.appendChild(marker)

  document.body.appendChild(div)
  const top = marker.offsetTop - textarea.scrollTop
  const left = marker.offsetLeft - textarea.scrollLeft
  document.body.removeChild(div)

  return { top, left }
}
