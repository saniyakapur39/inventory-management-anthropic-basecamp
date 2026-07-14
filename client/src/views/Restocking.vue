<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else>
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.budgetLabel') }}</h3>
        </div>
        <div class="budget-row">
          <input
            type="range"
            min="0"
            :max="budgetCeiling"
            :step="budgetStep"
            v-model.number="budget"
            class="budget-slider"
          />
          <span class="budget-value">{{ currencySymbol }}{{ budget.toLocaleString() }}</span>
        </div>
        <div class="budget-ceiling">
          {{ t('restocking.budgetCeilingLabel', { amount: currencySymbol + budgetCeiling.toLocaleString() }) }}
        </div>
      </div>

      <div class="card" v-if="candidates.length === 0">
        <p class="empty-state">{{ t('restocking.noCandidates') }}</p>
      </div>

      <div class="card" v-else>
        <div class="card-header">
          <h3 class="card-title">{{ t('restocking.recommendedItems') }}</h3>
        </div>

        <div class="summary-row">
          <span>{{ t('restocking.selectedCount', { count: selectedItems.length, total: candidates.length }) }}</span>
          <span>{{ t('restocking.budgetUsed', { used: currencySymbol + totalCost.toLocaleString(), budget: currencySymbol + budget.toLocaleString() }) }}</span>
        </div>

        <p v-if="budget === 0" class="hint">{{ t('restocking.noBudgetSelected') }}</p>

        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.demandGap') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.estimatedCost') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="candidate in candidates"
                :key="candidate.item_sku"
                :class="{ selected: isSelected(candidate), unselected: !isSelected(candidate) }"
              >
                <td><strong>{{ candidate.item_sku }}</strong></td>
                <td>{{ candidate.item_name }}</td>
                <td>
                  <span :class="['badge', candidate.trend]">
                    {{ t(`trends.${candidate.trend}`) }}
                  </span>
                </td>
                <td>{{ candidate.demand_gap }}</td>
                <td>{{ currencySymbol }}{{ candidate.unit_cost.toLocaleString() }}</td>
                <td>{{ candidate.recommended_quantity }}</td>
                <td>{{ currencySymbol }}{{ candidate.estimated_cost.toLocaleString() }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="place-order-row">
          <button
            class="place-order-btn"
            :disabled="selectedItems.length === 0 || submitting"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placingOrder') : t('restocking.placeOrder') }}
          </button>
          <span v-if="successMessage" class="success-message">{{ successMessage }}</span>
          <span v-if="submitError" class="error-message">{{ submitError }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency } = useI18n()

    const currencySymbol = computed(() => {
      return currentCurrency.value === 'JPY' ? '¥' : '$'
    })

    const loading = ref(true)
    const error = ref(null)
    const candidates = ref([])
    const budgetCeiling = ref(0)
    const budget = ref(0)

    const submitting = ref(false)
    const successMessage = ref(null)
    const submitError = ref(null)

    const budgetStep = computed(() => {
      return budgetCeiling.value > 5000 ? 100 : 50
    })

    const selectedItems = computed(() => {
      const included = []
      let runningTotal = 0
      for (const candidate of candidates.value) {
        if (runningTotal + candidate.estimated_cost <= budget.value) {
          included.push(candidate)
          runningTotal += candidate.estimated_cost
        }
      }
      return included
    })

    const totalCost = computed(() => {
      return selectedItems.value.reduce((sum, item) => sum + item.estimated_cost, 0)
    })

    const isSelected = (candidate) => {
      return selectedItems.value.some(item => item.item_sku === candidate.item_sku)
    }

    const loadRecommendations = async () => {
      try {
        loading.value = true
        error.value = null
        const response = await api.getRestockingRecommendations()
        candidates.value = response.candidates
        budgetCeiling.value = response.budget_ceiling
      } catch (err) {
        error.value = 'Failed to load restocking recommendations: ' + err.message
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      submitting.value = true
      successMessage.value = null
      submitError.value = null
      try {
        const result = await api.submitRestockOrder({
          budget: budget.value,
          items: selectedItems.value.map(c => ({
            item_sku: c.item_sku,
            item_name: c.item_name,
            quantity: c.recommended_quantity,
            unit_cost: c.unit_cost
          }))
        })
        successMessage.value = t('restocking.orderSubmitted', { orderNumber: result.order_number })
      } catch (err) {
        submitError.value = t('restocking.orderFailed')
        console.error('Failed to submit restock order:', err)
      } finally {
        submitting.value = false
      }
    }

    watch(budget, () => {
      successMessage.value = null
      submitError.value = null
    })

    onMounted(loadRecommendations)

    return {
      t,
      loading,
      error,
      candidates,
      budgetCeiling,
      budget,
      budgetStep,
      selectedItems,
      totalCost,
      isSelected,
      currencySymbol,
      submitting,
      successMessage,
      submitError,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-row {
  display: flex;
  align-items: center;
  gap: 1rem;
}

.budget-slider {
  flex: 1;
  accent-color: #2563eb;
  cursor: pointer;
}

.budget-value {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  min-width: 100px;
  text-align: right;
}

.budget-ceiling {
  margin-top: 0.5rem;
  font-size: 0.813rem;
  color: #64748b;
}

.summary-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
  font-size: 0.875rem;
  color: #475569;
  font-weight: 500;
}

.hint {
  font-size: 0.875rem;
  color: #64748b;
  font-style: italic;
  margin-bottom: 1rem;
}

.empty-state {
  color: #64748b;
  font-size: 0.938rem;
  text-align: center;
  padding: 1rem;
}

tbody tr.unselected {
  opacity: 0.45;
}

.place-order-row {
  display: flex;
  align-items: center;
  gap: 1rem;
  margin-top: 1.25rem;
}

.place-order-btn {
  padding: 0.625rem 1.5rem;
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 8px;
  font-size: 0.938rem;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}

.place-order-btn:hover:not(:disabled) {
  background: #1d4ed8;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.success-message {
  color: #059669;
  font-size: 0.875rem;
  font-weight: 500;
}

.error-message {
  color: #991b1b;
  font-size: 0.875rem;
  font-weight: 500;
}
</style>
