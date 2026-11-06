import type { ComponentType } from 'react'
import { BooleanField } from './Boolean'
import { CharField } from './Char'
import { DateField } from './Date'
import { DatetimeField } from './Datetime'
import { FloatField } from './Float'
import { HtmlField } from './Html'
import { IntegerField } from './Integer'
import { MarkdownField } from './Markdown'
import { Many2ManyField } from './Many2Many'
import { Many2OneField } from './Many2One'
import { One2ManyField } from './One2Many'
import { One2OneField } from './One2One'
import { SelectionField } from './Selection'
import { TextField } from './Text'
import type { FieldMeta, FieldSnippetProps } from './types'

const TYPE_COMPONENTS: Record<string, ComponentType<FieldSnippetProps>> = {
  char: CharField,
  text: TextField,
  html: HtmlField,
  markdown: MarkdownField,
  boolean: BooleanField,
  integer: IntegerField,
  float: FloatField,
  selection: SelectionField,
  date: DateField,
  datetime: DatetimeField,
  many2one: Many2OneField,
  one2one: One2OneField,
  one2many: One2ManyField,
  many2many: Many2ManyField,
}

const WIDGET_COMPONENTS: Record<string, ComponentType<FieldSnippetProps>> = {}

export function registerFieldWidget(
  name: string,
  component: ComponentType<FieldSnippetProps>,
): void {
  WIDGET_COMPONENTS[name] = component
}

export function resolveFieldComponent(
  field: FieldMeta,
  widget?: string,
): ComponentType<FieldSnippetProps> {
  if (widget && WIDGET_COMPONENTS[widget]) {
    return WIDGET_COMPONENTS[widget]
  }
  if (widget?.startsWith('many2one')) {
    return Many2OneField
  }
  if (widget?.startsWith('one2one')) {
    return One2OneField
  }
  if (widget?.startsWith('one2many')) {
    return One2ManyField
  }
  if (widget?.startsWith('many2many')) {
    return Many2ManyField
  }

  return TYPE_COMPONENTS[field.type] ?? CharField
}
