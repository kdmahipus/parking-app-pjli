import React, { useState, useEffect } from 'react';
import { reportsAPI, buildingsAPI, reservationsAPI } from '../../services/api';
import { Button } from '../../components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../../components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '../../components/ui/select';
import { Calendar } from '../../components/ui/calendar';
import { Popover, PopoverContent, PopoverTrigger } from '../../components/ui/popover';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '../../components/ui/table';
import { Badge } from '../../components/ui/badge';
import { toast } from 'sonner';
import { 
  BarChart3, Calendar as CalendarIcon, Building2, Download,
  TrendingUp, Users, Car, Sparkles
} from 'lucide-react';
import { 
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  LineChart, Line, Legend, PieChart, Pie, Cell
} from 'recharts';
import { format, subDays } from 'date-fns';
import { cn } from '../../lib/utils';

const Reports = () => {
  const [buildings, setBuildings] = useState([]);
  const [reservations, setReservations] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [aiInsights, setAiInsights] = useState('');
  const [loadingInsights, setLoadingInsights] = useState(false);

  const [filters, setFilters] = useState({
    building_id: '',
    start_date: subDays(new Date(), 30),
    end_date: new Date()
  });

  useEffect(() => {
    fetchData();
  }, []);

  useEffect(() => {
    if (buildings.length > 0) {
      fetchStats();
      fetchReservations();
    }
  }, [filters, buildings]);

  const fetchData = async () => {
    try {
      const buildingsRes = await buildingsAPI.getAll();
      setBuildings(buildingsRes.data);
    } catch (error) {
      toast.error('Failed to load data');
    } finally {
      setLoading(false);
    }
  };

  const fetchStats = async () => {
    try {
      const response = await reportsAPI.getStats({
        building_id: filters.building_id || undefined,
        start_date: format(filters.start_date, 'yyyy-MM-dd'),
        end_date: format(filters.end_date, 'yyyy-MM-dd')
      });
      setStats(response.data);
    } catch (error) {
      console.error('Failed to fetch stats:', error);
    }
  };

  const fetchReservations = async () => {
    try {
      const response = await reservationsAPI.getAll({
        building_id: filters.building_id || undefined
      });
      setReservations(response.data);
    } catch (error) {
      console.error('Failed to fetch reservations:', error);
    }
  };

  const fetchAIInsights = async () => {
    setLoadingInsights(true);
    try {
      const response = await reportsAPI.getAIInsights(filters.building_id || undefined);
      setAiInsights(response.data.insights);
    } catch (error) {
      toast.error('Failed to generate AI insights');
    } finally {
      setLoadingInsights(false);
    }
  };

  const exportToCSV = () => {
    const csv = [
      ['Date', 'Building', 'Floor', 'Slot', 'User', 'Vehicle', 'Status'],
      ...reservations.map(r => [
        r.date,
        r.building_name,
        r.floor_label,
        r.slot_label,
        r.user_name,
        r.vehicle_plate,
        r.status
      ])
    ].map(row => row.join(',')).join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `parking_report_${format(new Date(), 'yyyy-MM-dd')}.csv`;
    a.click();
  };

  const COLORS = ['#08263e', '#ec474e', '#518dca'];

  const pieData = stats ? [
    { name: 'Confirmed', value: stats.summary.confirmed },
    { name: 'Pending', value: stats.summary.pending },
    { name: 'Cancelled', value: stats.summary.cancelled }
  ] : [];

  const getStatusColor = (status) => {
    switch (status) {
      case 'confirmed': return 'bg-green-100 text-green-800';
      case 'pending': return 'bg-yellow-100 text-yellow-800';
      case 'cancelled': return 'bg-red-100 text-red-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-[#08263e]"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6" data-testid="reports-page">
      {/* Page Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-gray-800">Reports & Analytics</h1>
          <p className="text-gray-500">View parking trends and statistics</p>
        </div>
        <div className="flex gap-2">
          <Button 
            variant="outline"
            onClick={exportToCSV}
            data-testid="export-btn"
          >
            <Download className="w-4 h-4 mr-2" />
            Export CSV
          </Button>
          <Button 
            className="bg-[#08263e] hover:bg-[#051a2d] text-white"
            onClick={fetchAIInsights}
            disabled={loadingInsights}
            data-testid="ai-insights-btn"
          >
            <Sparkles className="w-4 h-4 mr-2" />
            {loadingInsights ? 'Generating...' : 'AI Insights'}
          </Button>
        </div>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="p-4">
          <div className="flex flex-col md:flex-row gap-4">
            <div className="flex-1">
              <Select 
                value={filters.building_id || 'all'} 
                onValueChange={(value) => setFilters({ ...filters, building_id: value === 'all' ? '' : value })}
              >
                <SelectTrigger data-testid="building-filter">
                  <Building2 className="w-4 h-4 mr-2" />
                  <SelectValue placeholder="All Buildings" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">All Buildings</SelectItem>
                  {buildings.map((building) => (
                    <SelectItem key={building.id} value={building.id}>
                      {building.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            
            <Popover>
              <PopoverTrigger asChild>
                <Button variant="outline" className="justify-start" data-testid="date-range-btn">
                  <CalendarIcon className="w-4 h-4 mr-2" />
                  {format(filters.start_date, 'MMM dd')} - {format(filters.end_date, 'MMM dd, yyyy')}
                </Button>
              </PopoverTrigger>
              <PopoverContent className="w-auto p-0" align="end">
                <Calendar
                  mode="range"
                  selected={{ from: filters.start_date, to: filters.end_date }}
                  onSelect={(range) => {
                    if (range?.from && range?.to) {
                      setFilters({ ...filters, start_date: range.from, end_date: range.to });
                    }
                  }}
                  numberOfMonths={2}
                />
              </PopoverContent>
            </Popover>
          </div>
        </CardContent>
      </Card>

      {/* Stats Overview */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card className="bg-gradient-to-br from-[#08263e] to-[#051a2d] text-white">
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-white/70 text-sm">Total Reservations</p>
                <p className="text-3xl font-bold">{stats?.summary.total_reservations || 0}</p>
              </div>
              <BarChart3 className="w-8 h-8 text-[#ec474e]" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-500 text-sm">Confirmed</p>
                <p className="text-3xl font-bold text-green-600">{stats?.summary.confirmed || 0}</p>
              </div>
              <TrendingUp className="w-8 h-8 text-green-600" />
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-gray-500 text-sm">Pending</p>
                <p className="text-3xl font-bold text-yellow-600">{stats?.summary.pending || 0}</p>
              </div>
              <CalendarIcon className="w-8 h-8 text-yellow-600" />
            </div>
          </CardContent>
        </Card>

        <Card className="bg-[#ec474e]">
          <CardContent className="p-4">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-[#08263e]/70 text-sm">Occupancy Rate</p>
                <p className="text-3xl font-bold text-[#08263e]">{stats?.summary.occupancy_rate || 0}%</p>
              </div>
              <Car className="w-8 h-8 text-[#08263e]" />
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Charts */}
      <div className="grid lg:grid-cols-2 gap-6">
        {/* Status Distribution */}
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Status Distribution</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={pieData}
                    cx="50%"
                    cy="50%"
                    innerRadius={60}
                    outerRadius={80}
                    paddingAngle={5}
                    dataKey="value"
                  >
                    {pieData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>

        {/* Daily Trend */}
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Daily Reservations</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-64">
              {stats?.daily_breakdown?.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={stats.daily_breakdown}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="date" tickFormatter={(val) => val.slice(5)} />
                    <YAxis />
                    <Tooltip />
                    <Legend />
                    <Line type="monotone" dataKey="total" stroke="#08263e" strokeWidth={2} name="Total" />
                    <Line type="monotone" dataKey="confirmed" stroke="#ec474e" strokeWidth={2} name="Confirmed" />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="flex items-center justify-center h-full text-gray-400">
                  No data available
                </div>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Building Comparison */}
      {stats?.building_breakdown?.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Building Comparison</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={stats.building_breakdown} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis type="number" />
                  <YAxis type="category" dataKey="building_name" width={150} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="total" fill="#08263e" name="Total Reservations" />
                  <Bar dataKey="confirmed" fill="#ec474e" name="Confirmed" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      )}

      {/* AI Insights */}
      {aiInsights && (
        <Card className="bg-gradient-to-br from-[#08263e]/5 to-[#ec474e]/5 border-[#08263e]/20">
          <CardHeader>
            <CardTitle className="text-lg flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-[#ec474e]" />
              AI-Powered Insights
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="prose prose-sm max-w-none">
              <p className="whitespace-pre-wrap text-gray-700">{aiInsights}</p>
            </div>
          </CardContent>
        </Card>
      )}

      {/* Recent Reservations Table */}
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Recent Reservations</CardTitle>
          <CardDescription>Latest booking activities</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Date</TableHead>
                <TableHead>User</TableHead>
                <TableHead>Building</TableHead>
                <TableHead>Slot</TableHead>
                <TableHead>Vehicle</TableHead>
                <TableHead>Status</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {reservations.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={6} className="text-center py-8 text-gray-500">
                    No reservations found
                  </TableCell>
                </TableRow>
              ) : (
                reservations.slice(0, 10).map((res) => (
                  <TableRow key={res.id}>
                    <TableCell>{format(new Date(res.date), 'MMM dd, yyyy')}</TableCell>
                    <TableCell>{res.user_name}</TableCell>
                    <TableCell>{res.building_name}</TableCell>
                    <TableCell className="font-mono">{res.slot_label}</TableCell>
                    <TableCell className="font-mono">{res.vehicle_plate}</TableCell>
                    <TableCell>
                      <Badge className={getStatusColor(res.status)}>
                        {res.status}
                      </Badge>
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
};

export default Reports;
