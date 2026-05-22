import { Pipe, PipeTransform } from '@angular/core';

/** Replaces all occurrences of `search` with `replacement` in a string. */
@Pipe({ name: 'replace', standalone: true })
export class ReplacePipe implements PipeTransform {
  transform(value: string, search: string, replacement: string): string {
    if (!value) return value;
    return value.split(search).join(replacement);
  }
}
