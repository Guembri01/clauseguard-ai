import { NgModule } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { BrowserAnimationsModule } from '@angular/platform-browser/animations';
import { HttpClientModule, HttpClient } from '@angular/common/http';
import { RouterModule } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { CommonModule } from '@angular/common';
import { StoreModule } from '@ngrx/store';
import { EffectsModule } from '@ngrx/effects';
import { StoreDevtoolsModule } from '@ngrx/store-devtools';
import { TranslateModule, TranslateLoader } from '@ngx-translate/core';
import { TranslateHttpLoader } from '@ngx-translate/http-loader';

import { AppRoutingModule } from './app-routing.module';
import { AppComponent } from './app.component';
import { CoreModule } from './core/core.module';
import { ShellComponent } from './core/components/shell/shell.component';
import { CommandPaletteComponent } from './core/components/command-palette/command-palette.component';
import { NotificationsDrawerComponent } from './core/components/notifications-drawer/notifications-drawer.component';
import { AskDrawerComponent } from './core/components/ask-drawer/ask-drawer.component';
import { appReducers } from './store/app.state';
import { AuthEffects } from './store/auth/auth.effects';
import { ContractsEffects } from './store/contracts/contracts.effects';
import { AnalysisEffects } from './store/analysis/analysis.effects';
import { environment } from '../environments/environment';

export function HttpLoaderFactory(http: HttpClient): TranslateHttpLoader {
  return new TranslateHttpLoader(http, './assets/i18n/', '.json');
}

@NgModule({
  declarations: [AppComponent, ShellComponent],
  imports: [
    BrowserModule,
    BrowserAnimationsModule,
    HttpClientModule,
    CommonModule,
    RouterModule,
    MatIconModule,
    AppRoutingModule,
    CoreModule,
    CommandPaletteComponent,
    NotificationsDrawerComponent,
    AskDrawerComponent,
    StoreModule.forRoot(appReducers),
    EffectsModule.forRoot([AuthEffects, ContractsEffects, AnalysisEffects]),
    StoreDevtoolsModule.instrument({
      maxAge: 25,
      logOnly: environment.production,
    }),
    TranslateModule.forRoot({
      defaultLanguage: 'en',
      loader: {
        provide: TranslateLoader,
        useFactory: HttpLoaderFactory,
        deps: [HttpClient],
      },
    }),
  ],
  bootstrap: [AppComponent],
})
export class AppModule {}
