import { Pipe, PipeTransform } from '@angular/core';
import { LanguageService } from '../services/language.service';

@Pipe({
  name: 'translate',
  standalone: true,
  pure: false,
})
export class TranslatePipe implements PipeTransform {
  constructor(private readonly language: LanguageService) {}

  transform(value: string | null | undefined): string {
    return value ? this.language.translate(value) : '';
  }
}
