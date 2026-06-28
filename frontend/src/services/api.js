import axios from 'axios';

// Axios instance using configured proxy or direct path
const apiClient = axios.create({
  baseURL: '',
  headers: {
    'Content-Type': 'application/json',
  },
});

export default {
  /**
   * Dịch văn bản Trung -> Việt
   * @param {string} text 
   * @param {string} mode 
   * @param {string} wrap 
   * @param {string} algorithm 
   * @param {boolean} prioritizeNames 
   */
  async translate(text, mode = 'vietphrase_one', wrap = 'none', algorithm = 'smart', prioritizeNames = true) {
    const response = await apiClient.post('/api/translate', {
      text,
      mode,
      wrap,
      algorithm,
      prioritize_names: prioritizeNames,
    });
    return response.data;
  },

  /**
   * Lấy số lượng từ của các từ điển
   */
  async getStats() {
    const response = await apiClient.get('/api/dict/stats');
    return response.data;
  },

  /**
   * Tìm kiếm trong từ điển
   * @param {string} query 
   * @param {string} dictType 
   * @param {number} limit 
   * @param {boolean} exact
   */
  async searchDict(query, dictType = '', limit = 100, exact = false) {
    const response = await apiClient.get('/api/dict/search', {
      params: {
        q: query,
        dict_type: dictType || undefined,
        limit,
        exact: exact || undefined,
      },
    });
    return response.data;
  },

  /**
   * Thêm hoặc cập nhật một từ
   * @param {string} dictType 
   * @param {string} key 
   * @param {string} value 
   */
  async updateEntry(dictType, key, value) {
    const response = await apiClient.post(`/api/dict/${dictType}`, {
      key,
      value,
    });
    return response.data;
  },

  /**
   * Xóa một từ khỏi từ điển
   * @param {string} dictType 
   * @param {string} key 
   */
  async deleteEntry(dictType, key) {
    const response = await apiClient.delete(`/api/dict/${dictType}`, {
      params: { key },
    });
    return response.data;
  },

  /**
   * Tra cứu từ điển CC-CEDICT và Thiều Chửu
   * @param {string} query 
   */
  async lookupDict(query) {
    const response = await apiClient.get('/api/dict/lookup', {
      params: { q: query },
    });
    return response.data;
  },
};
