// A12 New plot (FR-A10): name, crop, state/district (default from the profile, or "Use my location"),
// area in hectares or acres. The server looks up soil on create (up to 10 s), so saving can take a moment;
// on success the plot detail replaces this screen.
import { router } from 'expo-router';
import { api } from '@/src/api';
import { useAuth } from '@/src/auth';
import { Header, Screen } from '@/src/components';
import { useI18n } from '@/src/i18n';
import { PlotForm } from '@/src/plots/PlotForm';

export default function NewPlot() {
  const { t } = useI18n();
  const { user } = useAuth();
  const region = user?.region
    ? { state: user.region.state, district: user.region.district, lat: null, lon: null }
    : undefined;
  return (
    <Screen>
      <Header title={t('plots.new.title')} />
      <PlotForm
        initial={{ region }}
        submitLabel={t('plots.new.submit')}
        busyHint={t('plots.new.soilHint')}
        onSubmit={async (v) => {
          const plot = await api.createPlot({
            name: v.name, crop: v.crop, state: v.state, district: v.district, area_ha: v.area_ha,
            ...(v.lat != null && v.lon != null ? { lat: v.lat, lon: v.lon } : {}),
          });
          router.replace({ pathname: '/plot/[id]', params: { id: String(plot.id) } });
        }}
      />
    </Screen>
  );
}
