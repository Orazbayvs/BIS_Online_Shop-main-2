import { TranslatePipe } from '../../pipes/translate.pipe';
import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink, Router } from '@angular/router';
import { AuthService } from '../../services/auth.service';
import { MapComponent } from '../../components/map/map';
import { apiErrorMessage } from '../../utils/http';

@Component({
  selector: 'app-register',
  standalone: true,
  imports: [TranslatePipe, CommonModule, FormsModule, RouterLink, MapComponent],
  template: `
    <div class="register-page">
      <div class="register-card fade-in">
        <div class="register-header">
          <h2>{{ "Create Account" | translate }}</h2>
          <p>{{ "Join Online Shop today and start shopping or selling." | translate }}</p>
        </div>
        
        <form (ngSubmit)="onRegister()" #regForm="ngForm">
          <div class="role-selection">
            <label>{{ "I want to be a:" | translate }}</label>
            <div class="role-btns">
              <div class="role-option" [class.active]="userData.role === 'buyer'" (click)="userData.role = 'buyer'">
                 <i class="fas fa-shopping-bag"></i>
                 <span>{{ "Buyer" | translate }}</span>
              </div>
              <div class="role-option" [class.active]="userData.role === 'seller'" (click)="userData.role = 'seller'">
                 <i class="fas fa-store"></i>
                 <span>{{ "Seller" | translate }}</span>
              </div>
            </div>
          </div>

          <!-- Seller Warning -->
          <div class="seller-warning" *ngIf="userData.role === 'seller'">
            <i class="fas fa-exclamation-triangle"></i>
            <p>{{ "Your seller account lets you publish and manage your own catalogue listings." | translate }}</p>
          </div>

          <div class="form-grid">
            <div class="form-group">
              <label for="fname">{{ "First Name" | translate }}</label>
              <input type="text" id="fname" name="fname" [(ngModel)]="userData.first_name" required [placeholder]='"John" | translate'>
            </div>
            <div class="form-group">
              <label for="lname">{{ "Last Name" | translate }}</label>
              <input type="text" id="lname" name="lname" [(ngModel)]="userData.last_name" required [placeholder]='"Doe" | translate'>
            </div>
          </div>

          <div class="form-group">
            <label for="email">{{ "Email Address" | translate }}</label>
            <input type="email" id="email" name="email" [(ngModel)]="userData.email" required [placeholder]='"john@example.com" | translate'>
          </div>

          <div class="form-group">
            <label for="phone">{{ "Phone (optional)" | translate }}</label>
            <input type="tel" id="phone" name="phone" [(ngModel)]="userData.phone" maxlength="20" [placeholder]='"+7 700 000 00 00" | translate'>
          </div>

          <div class="form-group">
            <label for="address">{{ "Address" | translate }}</label>
            <input type="text" id="address" name="address" [(ngModel)]="userData.address" maxlength="200" required [placeholder]='"Street, building, apartment, city" | translate'>
          </div>

          <div class="form-group">
            <label for="password">{{ "Password" | translate }}</label>
            <input type="password" id="password" name="password" [(ngModel)]="userData.password" required minlength="8" autocomplete="new-password" [placeholder]='"At least 8 characters" | translate'>
          </div>

          <!-- Seller Specific Fields -->
          <div class="seller-fields" *ngIf="userData.role === 'seller'">
            <div class="form-group">
              <label for="shopName">{{ "Shop Name" | translate }}</label>
              <input type="text" id="shopName" name="shopName" [(ngModel)]="userData.shop_name" required [placeholder]='"My Amazing Shop" | translate'>
            </div>
            <div class="form-group">
              <label for="shopAddr">{{ "Shop Address" | translate }}</label>
              <div class="input-with-btn">
                <input type="text" id="shopAddr" name="shopAddr" [(ngModel)]="userData.shop_address" required [placeholder]='"Enter address to see on map..." | translate'>
                <button type="button" class="btn-icon" (click)="showOnMap()"><i class="fas fa-map-marker-alt"></i></button>
              </div>
            </div>
          </div>

          <p *ngIf="registrationError" class="registration-error" role="alert">{{registrationError}}</p>
          <button type="submit" class="btn btn-primary btn-block" [disabled]="regForm.invalid || submitting">
            {{ submitting ? 'Creating account…' : 'Create Account' | translate }} <i class="fas fa-user-plus"></i>
          </button>
        </form>

        <div class="register-footer">
          <p>{{ "Already have an account?" | translate }} <a routerLink="/login">{{ "Login" | translate }}</a></p>
        </div>
      </div>

      <!-- Real Map Preview -->
      <div class="map-wrapper" *ngIf="userData.role === 'seller'">
         <app-map [address]="mapAddress"></app-map>
      </div>
    </div>
  `,
  styles: [`
    .register-page {
      min-height: 90vh;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      background: var(--bg-offset);
      padding: 60px 20px;
      gap: 30px;
    }

    .register-card {
      background: white;
      padding: 40px;
      border-radius: 16px;
      box-shadow: 0 10px 40px rgba(0,0,0,0.05);
      width: 100%;
      max-width: 550px;
    }

    .register-header { text-align: center; margin-bottom: 30px; }
    .register-header h2 { font-size: 1.8rem; margin-bottom: 8px; font-weight: 700; }
    
    .role-selection { margin-bottom: 25px; }
    .role-selection label { display: block; margin-bottom: 15px; font-weight: 600; text-align: center; }
    
    .role-btns {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 15px;
    }

    .role-option {
      border: 2px solid var(--border);
      padding: 15px;
      border-radius: 12px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 10px;
      cursor: pointer;
      transition: var(--transition);
    }

    .role-option i { font-size: 1.5rem; color: var(--text-light); }
    .role-option span { font-weight: 600; font-size: 0.9rem; }

    .role-option:hover { border-color: var(--primary); }
    .role-option.active {
      border-color: var(--primary);
      background: rgba(37, 99, 235, 0.05);
    }
    .role-option.active i { color: var(--primary); }

    .seller-warning {
      background: #fff5f5;
      border: 1px solid #feb2b2;
      padding: 15px;
      border-radius: 8px;
      margin-bottom: 25px;
      display: flex;
      gap: 12px;
      align-items: flex-start;
      color: #c53030;
      font-size: 0.85rem;
    }

    .seller-warning i { font-size: 1.2rem; margin-top: 2px; }

    .form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 15px; }
    .form-group { margin-bottom: 20px; }
    .form-group label { display: block; margin-bottom: 8px; font-weight: 500; font-size: 0.85rem; }
    
    .form-group input {
      width: 100%;
      padding: 12px;
      border: 1px solid var(--border);
      border-radius: var(--radius);
      outline: none;
      font-family: inherit;
    }

    .input-with-btn { position: relative; }
    .btn-icon {
      position: absolute;
      right: 10px;
      top: 50%;
      transform: translateY(-50%);
      background: var(--primary);
      color: white;
      border: none;
      width: 35px;
      height: 35px;
      border-radius: 6px;
      cursor: pointer;
    }

    .btn-block { width: 100%; padding: 14px; margin-top: 20px; }

    .register-footer { margin-top: 25px; text-align: center; color: var(--text-light); font-size: 0.9rem; }
    .register-footer a { color: var(--primary); font-weight: 600; }
    .registration-error { color: #b91c1c; font-size: .9rem; margin-top: 14px; }

    .map-wrapper {
      width: 100%;
      max-width: 550px;
      border-radius: 16px;
      overflow: hidden;
      box-shadow: 0 10px 40px rgba(0,0,0,0.1);
    }
  `]
})
export class RegisterComponent {
  userData = {
    role: 'buyer',
    first_name: '',
    last_name: '',
    email: '',
    phone: '',
    address: '',
    password: '',
    shop_name: '',
    shop_address: ''
  };

  mapAddress = '';
  registrationError = '';
  submitting = false;

  constructor(private auth: AuthService, private router: Router) {}

  onRegister() {
    if (this.submitting) return;
    this.registrationError = '';
    this.submitting = true;
    this.auth.register(this.userData).subscribe({
      next: () => this.router.navigate(['/login'], { queryParams: { registered: '1' } }),
      error: (err) => {
        this.submitting = false;
        this.registrationError = apiErrorMessage(err, 'Registration failed. Please check the form and try again.');
      }
    });
  }

  showOnMap() {
    this.mapAddress = this.userData.shop_address;
  }
}
