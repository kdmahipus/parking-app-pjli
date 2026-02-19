import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { Button } from '../components/ui/button';
import { Input } from '../components/ui/input';
import { Label } from '../components/ui/label';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../components/ui/tabs';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../components/ui/select';
import { toast } from 'sonner';
import { Car, Building2, Shield } from 'lucide-react';

const LoginPage = () => {
  const navigate = useNavigate();
  const { login, register } = useAuth();
  const [loading, setLoading] = useState(false);
  
  // Login form state
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  
  // Register form state
  const [registerData, setRegisterData] = useState({
    email: '',
    password: '',
    first_name: '',
    last_name: '',
    company: 'Cebuana Lhuillier',
    role: 'user'
  });

  const handleLogin = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const user = await login(loginEmail, loginPassword);
      toast.success(`Welcome back, ${user.first_name}!`);
      
      // Redirect based on role
      if (user.role === 'admin') {
        navigate('/admin');
      } else if (user.role === 'attendant') {
        navigate('/attendant');
      } else {
        navigate('/dashboard');
      }
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const user = await register(registerData);
      toast.success(`Account created! Welcome, ${user.first_name}!`);
      navigate('/dashboard');
    } catch (error) {
      toast.error(error.response?.data?.detail || 'Registration failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen relative overflow-hidden">
      {/* Background - Gradient with depth */}
      <div className="absolute inset-0" style={{ background: 'linear-gradient(135deg, #051a2d 0%, #08263e 40%, #0d3454 70%, #08263e 100%)' }}>
        {/* Grid pattern */}
        <div className="absolute inset-0 opacity-[0.06]">
          <svg className="w-full h-full" xmlns="http://www.w3.org/2000/svg">
            <defs>
              <pattern id="grid" width="60" height="60" patternUnits="userSpaceOnUse">
                <path d="M 60 0 L 0 0 0 60" fill="none" stroke="white" strokeWidth="0.5"/>
              </pattern>
            </defs>
            <rect width="100%" height="100%" fill="url(#grid)" />
          </svg>
        </div>
        {/* Radial glow behind left content */}
        <div className="absolute top-1/2 left-1/4 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] rounded-full" style={{ background: 'radial-gradient(circle, rgba(81,141,202,0.12) 0%, transparent 70%)' }} />
        {/* Accent glow top-right */}
        <div className="absolute top-0 right-0 w-[400px] h-[400px] rounded-full" style={{ background: 'radial-gradient(circle, rgba(236,71,78,0.08) 0%, transparent 70%)' }} />
      </div>

      {/* Content */}
      <div className="relative z-10 min-h-screen flex items-center justify-center p-4 md:p-8">
        <div className="w-full max-w-5xl grid md:grid-cols-2 gap-8 items-center">
          
          {/* Left side - Branding */}
          <div className="text-white space-y-6 animate-fadeIn">
            <div className="flex items-center gap-3">
              <img 
                src="/cl-logo.png" 
                alt="Cebuana Lhuillier" 
                className="h-16 w-auto drop-shadow-[0_2px_8px_rgba(255,255,255,0.15)]"
              />
            </div>
            
            <h2 className="text-4xl md:text-5xl font-extrabold leading-tight drop-shadow-[0_2px_4px_rgba(0,0,0,0.3)]">
              Reserve Your<br/>
              <span className="text-[#ec474e] drop-shadow-[0_2px_8px_rgba(236,71,78,0.4)]">Parking Spot</span><br/>
              with Ease
            </h2>
            
            <p className="text-white/90 text-lg max-w-md">
              Seamlessly book, manage, and track your parking reservations across all Cebuana Lhuillier buildings.
            </p>
            
            <div className="flex gap-6 pt-4">
              <div className="flex items-center gap-2 bg-white/10 rounded-full px-4 py-2 backdrop-blur-sm">
                <Building2 className="w-5 h-5 text-[#ec474e]" />
                <span className="text-sm font-medium">Multiple Buildings</span>
              </div>
              <div className="flex items-center gap-2 bg-white/10 rounded-full px-4 py-2 backdrop-blur-sm">
                <Shield className="w-5 h-5 text-[#ec474e]" />
                <span className="text-sm font-medium">Secure Access</span>
              </div>
            </div>
          </div>

          {/* Right side - Auth Form */}
          <Card className="backdrop-blur-xl bg-white shadow-2xl border-0 animate-fadeIn" style={{ animationDelay: '0.2s' }}>
            <CardHeader className="text-center pb-2">
              <CardTitle className="text-2xl text-[#08263e]">Welcome</CardTitle>
              <CardDescription>Sign in to your account</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleLogin} className="space-y-4">
                <div className="space-y-2">
                  <Label htmlFor="login-email">Email</Label>
                  <Input
                    id="login-email"
                    type="email"
                    placeholder="your.email@cebuana.com"
                    value={loginEmail}
                    onChange={(e) => setLoginEmail(e.target.value)}
                    required
                    data-testid="login-email-input"
                    className="h-11"
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="login-password">Password</Label>
                  <Input
                    id="login-password"
                    type="password"
                    placeholder="Enter your password"
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    required
                    data-testid="login-password-input"
                    className="h-11"
                  />
                </div>
                <Button 
                  type="submit" 
                  className="w-full h-11 bg-[#ec474e] hover:bg-[#d63a41] text-white rounded-full font-semibold"
                  disabled={loading}
                  data-testid="login-submit-btn"
                >
                  {loading ? 'Signing in...' : 'Sign In'}
                </Button>
                <p className="text-xs text-center text-gray-400 mt-2">Contact your administrator if you need an account</p>
              </form>
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
};

export default LoginPage;
